"""Coalition solver implementation using Google OR-Tools CP-SAT."""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
import time

# Ensure config DLL loader runs first on Windows
from app.config import BASE_DIR
from app.domain.models import WorkPackage, Bid, AgentCard, Award, AwardStatus, BidStatus

try:
    from ortools.sat.python import cp_model
    ORTOOLS_AVAILABLE = True
except Exception as e:
    ORTOOLS_AVAILABLE = False
    _ortools_error = str(e)


class CoalitionSelector(ABC):
    """Abstract interface for coalition selection."""

    @abstractmethod
    def select_coalition(
        self,
        work_package: WorkPackage,
        agent_cards: Dict[str, AgentCard],
        bids: List[Bid],
        deadline_minutes_limit: Optional[float] = None,
    ) -> Award:
        """Select the optimal coalition of agents to fulfill the work package."""
        pass


class OrToolsCoalitionSelector(CoalitionSelector):
    """OR-Tools CP-SAT deterministic coalition selector."""

    def select_coalition(
        self,
        work_package: WorkPackage,
        agent_cards: Dict[str, AgentCard],
        bids: List[Bid],
        deadline_minutes_limit: Optional[float] = None,
    ) -> Award:
        if not ORTOOLS_AVAILABLE:
            raise RuntimeError(f"OR-Tools CP-SAT is not available: {_ortools_error}")

        # Filter valid bids matching world_version and allowed status
        valid_bids: Dict[str, Bid] = {}
        for b in bids:
            if b.status in (BidStatus.SUBMITTED, BidStatus.ACCEPTED):
                if b.world_version == work_package.world_version:
                    agent = agent_cards.get(b.agent_id)
                    if agent and agent.available:
                        # Verify capabilities offered are within agent permissions
                        offered_valid = [c for c in b.offered_capabilities if c in agent.capabilities]
                        if offered_valid:
                            valid_bids[b.agent_id] = b

        required_caps = list(work_package.required_capabilities)
        model = cp_model.CpModel()
        agent_vars = {}

        # 1. Binary decision variables for each valid agent bid
        for agent_id in valid_bids.keys():
            agent_vars[agent_id] = model.NewBoolVar(f"select_{agent_id}")

        # 2. Hard constraint: all required capabilities must be covered
        missing_capabilities = []
        coverage_map: Dict[str, List[str]] = {}

        for cap in required_caps:
            providing_agents = [
                agent_id
                for agent_id, b in valid_bids.items()
                if cap in b.offered_capabilities
            ]
            coverage_map[cap] = providing_agents
            if not providing_agents:
                missing_capabilities.append(cap)
            else:
                model.Add(sum(agent_vars[aid] for aid in providing_agents) >= 1)

        # 3. If any required capability cannot be provided by any available agent, return infeasible immediately
        if missing_capabilities:
            explanation = (
                f"Infeasible: Required capabilities {missing_capabilities} have no available agents "
                f"with valid bids in world version {work_package.world_version}."
            )
            return Award(
                work_package_id=work_package.id,
                selected_agent_ids=[],
                objective_value=float("inf"),
                covered_capabilities=[],
                constraint_evidence={
                    "status": "INFEASIBLE",
                    "reason": explanation,
                    "missing_capabilities": missing_capabilities,
                    "available_agents": list(valid_bids.keys()),
                },
                world_version=work_package.world_version,
                status=AwardStatus.FAILED,
            )

        # 4. Deadline / duration constraint (if specified)
        if deadline_minutes_limit is not None and deadline_minutes_limit > 0:
            for aid, b in valid_bids.items():
                if b.duration_minutes > deadline_minutes_limit:
                    model.Add(agent_vars[aid] == 0)

        # 5. Multi-objective formulation via hierarchical scaling
        # Priority order:
        # 1. Minimize risk (weight: 10,000,000)
        # 2. Minimize duration (weight: 100,000)
        # 3. Minimize team size (weight: 10,000)
        # 4. Minimize cost (weight: 100)
        objective_terms = []
        for aid, b in valid_bids.items():
            card = agent_cards[aid]
            risk_int = int(round((b.risk or card.risk) * 1000))
            duration_int = int(round((b.duration_minutes or card.estimated_minutes) * 10))
            cost_int = int(round(b.cost * 100))
            
            agent_cost_coeff = (
                risk_int * 10000000 +
                duration_int * 100000 +
                1 * 10000 +
                cost_int
            )
            objective_terms.append(agent_vars[aid] * agent_cost_coeff)

        if objective_terms:
            model.Minimize(sum(objective_terms))

        # Solve model
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 5.0
        status = solver.Solve(model)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            selected_ids = [
                aid for aid, var in agent_vars.items() if solver.Value(var) == 1
            ]
            
            # Compute covered capabilities
            covered = set()
            for aid in selected_ids:
                covered.update(valid_bids[aid].offered_capabilities)

            total_risk = sum(valid_bids[aid].risk for aid in selected_ids)
            total_duration = sum(valid_bids[aid].duration_minutes for aid in selected_ids)
            total_cost = sum(valid_bids[aid].cost for aid in selected_ids)

            evidence = {
                "status": "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
                "solver_wall_time_sec": solver.WallTime(),
                "objective_value": solver.ObjectiveValue(),
                "selected_agents": selected_ids,
                "team_size": len(selected_ids),
                "total_risk": round(total_risk, 3),
                "total_duration_minutes": round(total_duration, 2),
                "total_cost": round(total_cost, 2),
                "required_capabilities": required_caps,
                "coverage_map": {c: [a for a in coverage_map[c] if a in selected_ids] for c in required_caps},
                "agent_bids": {
                    aid: {
                        "offered_capabilities": valid_bids[aid].offered_capabilities,
                        "duration": valid_bids[aid].duration_minutes,
                        "risk": valid_bids[aid].risk,
                        "cost": valid_bids[aid].cost,
                        "rationale": valid_bids[aid].rationale,
                    }
                    for aid in selected_ids
                },
                "explanation": (
                    f"Selected smallest viable coalition {selected_ids} covering all {len(required_caps)} "
                    f"required capabilities with minimal cumulative risk ({total_risk:.2f}) and duration ({total_duration:.1f}m)."
                ),
            }

            return Award(
                work_package_id=work_package.id,
                selected_agent_ids=selected_ids,
                objective_value=float(solver.ObjectiveValue()),
                covered_capabilities=sorted(list(covered)),
                constraint_evidence=evidence,
                world_version=work_package.world_version,
                status=AwardStatus.PROPOSED,
            )
        else:
            status_name = solver.StatusName(status)
            return Award(
                work_package_id=work_package.id,
                selected_agent_ids=[],
                objective_value=float("inf"),
                covered_capabilities=[],
                constraint_evidence={
                    "status": status_name,
                    "reason": f"OR-Tools CP-SAT returned {status_name}. Constraints could not be satisfied.",
                    "required_capabilities": required_caps,
                    "coverage_map": coverage_map,
                },
                world_version=work_package.world_version,
                status=AwardStatus.FAILED,
            )

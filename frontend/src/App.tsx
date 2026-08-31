import React from 'react';
import { MissionProvider, useMission } from './context/MissionContext';
import { TopBar } from './components/TopBar';
import { AutonomyRail } from './components/AutonomyRail';
import { MissionStage } from './components/MissionStage';
import { AssemblyField } from './components/AssemblyField';
import { WorkloadTelemetry } from './components/WorkloadTelemetry';
import { EventLedger } from './components/EventLedger';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { IdleExperience } from './components/IdleExperience';

const MainDashboard: React.FC = () => {
  const { isRunning, workload, events } = useMission();

  // Show idle experience only if no run has started yet and no events logged
  const showIdle = !isRunning && !workload.isObserved && events.length === 0;

  return (
    <div className="min-h-screen bg-reflex-bg flex flex-col font-sans">
      <TopBar />
      <AutonomyRail />

      <main className="flex-1 max-w-7xl w-full mx-auto p-4 md:p-6 space-y-6">
        {showIdle ? (
          <IdleExperience />
        ) : (
          <>
            {/* Center Stage: Observed Workload & Live Health */}
            <MissionStage />

            {/* Assembly Field: 4 Capabilities & Coalition Solver */}
            <AssemblyField />

            {/* Bottom Grid: Workload Telemetry & Event Ledger */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-4">
                <WorkloadTelemetry />
              </div>
              <div className="lg:col-span-8">
                <EventLedger />
              </div>
            </div>
          </>
        )}
      </main>

      {/* Forensic Evidence Slide-Over Drawer */}
      <EvidenceDrawer />
    </div>
  );
};

export function App() {
  return (
    <MissionProvider>
      <MainDashboard />
    </MissionProvider>
  );
}

export default App;

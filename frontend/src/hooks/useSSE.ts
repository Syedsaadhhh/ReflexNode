import { useEffect, useRef, useState, useCallback } from 'react';
import { BackendEvent } from '../types';

export type SSEConnectionState = 'CONNECTING' | 'CONNECTED' | 'DISCONNECTED' | 'POLLING_FALLBACK';

export function useSSE(onEventReceived: (event: BackendEvent) => void) {
  const [connectionState, setConnectionState] = useState<SSEConnectionState>('CONNECTING');
  const [lastHeartbeat, setLastHeartbeat] = useState<number>(Date.now());
  const eventSourceRef = useRef<EventSource | null>(null);
  const seenEventIdsRef = useRef<Set<string>>(new Set());
  const reconnectAttemptsRef = useRef<number>(0);
  const reconnectTimerRef = useRef<any>(null);

  const connect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    setConnectionState('CONNECTING');
    const es = new EventSource('/api/missions/current/stream');
    eventSourceRef.current = es;

    es.onopen = () => {
      setConnectionState('CONNECTED');
      reconnectAttemptsRef.current = 0;
    };

    es.onmessage = (e) => {
      if (!e.data || e.data.trim() === '' || e.data.startsWith(':')) {
        setLastHeartbeat(Date.now());
        return;
      }

      try {
        const parsed: BackendEvent = JSON.parse(e.data);
        if (parsed.id && !seenEventIdsRef.current.has(parsed.id)) {
          seenEventIdsRef.current.add(parsed.id);
          onEventReceived(parsed);
        }
      } catch (err) {
        console.warn('[SSE] Failed to parse event frame:', e.data, err);
      }
    };

    es.onerror = () => {
      setConnectionState('DISCONNECTED');
      es.close();

      const delay = Math.min(1000 * Math.pow(1.5, reconnectAttemptsRef.current), 8000);
      reconnectAttemptsRef.current += 1;

      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = setTimeout(() => {
        connect();
      }, delay);
    };
  }, [onEventReceived]);

  useEffect(() => {
    connect();
    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
      clearTimeout(reconnectTimerRef.current);
    };
  }, [connect]);

  return { connectionState, lastHeartbeat };
}

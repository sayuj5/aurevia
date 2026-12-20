import { useEffect, useRef, useState } from 'react'
import { getAuthToken, getWsBaseUrl } from '../api/client'
import { useStore } from '../store/useStore'

export type TriageConnectionState = 'connecting' | 'live' | 'offline'

interface RiskEscalationPayload {
  caseId: string
  score: number
  tier?: 'low' | 'moderate' | 'high' | 'critical'
}

interface TriageSocketMessage {
  type: 'RISK_ESCALATION' | 'EMERGENCY_ALERT'
  payload: RiskEscalationPayload | Record<string, unknown>
}

export function useTriageWebSocket(customBaseUrl?: string) {
  const isAuthenticated = useStore((s) => s.isAuthenticated)
  const [status, setStatus] = useState<TriageConnectionState>('offline')
  const socketRef = useRef<WebSocket | null>(null)
  const updateCaseRisk = useStore((s) => s.updateCaseRisk)
  const addLiveNotification = useStore((s) => s.addLiveNotification)

  useEffect(() => {
    const token = getAuthToken()
    if (!isAuthenticated || !token) {
      return
    }

    const base = (customBaseUrl || getWsBaseUrl()).replace(/\/+$/, '')
    const wsUrl = `${base}/api/v1/ws?token=${encodeURIComponent(token)}`

    let socket: WebSocket | null = null
    try {
      socket = new WebSocket(wsUrl)
      socketRef.current = socket

      socket.onopen = () => setStatus('live')

      socket.onmessage = (event) => {
        try {
          const msg: TriageSocketMessage = JSON.parse(event.data)
          if (msg.type === 'RISK_ESCALATION') {
            const { caseId, score, tier } = msg.payload as RiskEscalationPayload
            updateCaseRisk(caseId, score, tier)
          } else if (msg.type === 'EMERGENCY_ALERT') {
            addLiveNotification(msg.payload as never)
          }
        } catch {
          // Malformed payload — ignore rather than crash the dashboard
        }
      }

      socket.onerror = () => setStatus('offline')
      socket.onclose = () => setStatus('offline')
    } catch {
      // Connection creation failed
    }

    return () => {
      socket?.close()
      socketRef.current = null
    }
  }, [customBaseUrl, isAuthenticated, updateCaseRisk, addLiveNotification])

  return status
}

import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function fmtDate(value?: string | null, withTime = true) {
  if (!value) return '—'
  const d = new Date(value)
  if (isNaN(d.getTime())) return '—'
  const date = d.toLocaleDateString('fr-FR', { day: '2-digit', month: 'short', year: 'numeric' })
  if (!withTime) return date
  return `${date} ${d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}`
}

export function fmtRelative(value?: string | null) {
  if (!value) return '—'
  const d = new Date(value).getTime()
  const diff = Date.now() - d
  const min = Math.round(diff / 60000)
  if (min < 1) return "à l'instant"
  if (min < 60) return `il y a ${min} min`
  const h = Math.round(min / 60)
  if (h < 24) return `il y a ${h} h`
  const days = Math.round(h / 24)
  if (days < 30) return `il y a ${days} j`
  return fmtDate(value, false)
}

export function fmtDuration(seconds?: number | null) {
  if (seconds === null || seconds === undefined) return '—'
  const abs = Math.abs(seconds)
  const sign = seconds < 0 ? '-' : ''
  const h = Math.floor(abs / 3600)
  const m = Math.floor((abs % 3600) / 60)
  if (h >= 24) {
    const d = Math.floor(h / 24)
    return `${sign}${d}j ${h % 24}h`
  }
  if (h > 0) return `${sign}${h}h ${String(m).padStart(2, '0')}m`
  return `${sign}${m}m`
}

export function hoursToHuman(h?: number | null) {
  if (h === null || h === undefined) return '—'
  return fmtDuration(Math.round(h * 3600))
}

export function initials(name?: string | null) {
  if (!name) return '?'
  const parts = name.trim().split(/\s+/)
  return ((parts[0]?.[0] || '') + (parts[1]?.[0] || '')).toUpperCase() || name[0].toUpperCase()
}

export const STATUS_LABELS: Record<string, string> = {
  new: 'Nouveau', qualification: 'Qualification', open: 'Ouvert', assigned: 'Assigné',
  in_progress: 'En cours', pending: 'En attente', resolved: 'Résolu', closed: 'Fermé',
}
export const CRITICALITY_LABELS: Record<string, string> = {
  low: 'Faible', normal: 'Modérée', high: 'Élevée', critical: 'Critique',
}
export const PRIORITY_LABELS: Record<string, string> = {
  low: 'Basse', normal: 'Normale', high: 'Haute', critical: 'Critique',
}
export const TYPE_LABELS: Record<string, string> = {
  incident: 'Incident', request: 'Demande', problem: 'Problème', change: 'Changement',
}
export const APPROVAL_LABELS: Record<string, string> = {
  none: 'Non requise', pending: "En attente d'approbation", approved: 'Approuvée', rejected: 'Refusée',
}
export const APPROVAL_TONES: Record<string, 'neutral' | 'amber' | 'green' | 'red'> = {
  none: 'neutral', pending: 'amber', approved: 'green', rejected: 'red',
}
export const ROLE_LABELS: Record<string, string> = {
  admin: 'Super Administrateur', itsm_admin: 'Administrateur ITSM', support_manager: 'Responsable Support',
  agent_l1: 'Agent Support N1', agent_l2: 'Agent Support N2', agent_l3: 'Agent Support N3',
  requester: 'Demandeur', auditor: 'Auditeur',
}
export const CHANGE_STATUS_LABELS: Record<string, string> = {
  draft: 'Brouillon', assessment: 'Analyse', pending_approval: "En attente d'approbation", approved: 'Approuvé',
  rejected: 'Rejeté', scheduled: 'Planifié', in_progress: 'En exécution', completed: 'Terminé',
  failed: 'Échoué', cancelled: 'Annulé',
}
export const PROBLEM_STATUS_LABELS: Record<string, string> = {
  identified: 'Identifié', investigating: 'En analyse', known_error: 'Erreur connue',
  workaround: 'Solution temporaire', resolved: 'Résolu', closed: 'Fermé',
}
export const ASSET_TYPE_LABELS: Record<string, string> = {
  computer: 'Ordinateur', printer: 'Imprimante', server: 'Serveur', network: 'Équipement réseau',
  software: 'Logiciel / Licence', other: 'Autre',
}
export const ASSET_STATUS_LABELS: Record<string, string> = {
  in_use: 'En service', in_stock: 'En stock', maintenance: 'En maintenance', retired: 'Retiré', lost: 'Perdu',
}
export const ASSET_CRITICALITY_LABELS: Record<string, string> = {
  low: 'Faible', normal: 'Normale', high: 'Haute', critical: 'Critique',
}

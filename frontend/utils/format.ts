/** The backend sends UTC times without a time zone mark. */
export function formatTime(value: string | null | undefined): string {
  if (!value) return '';
  return new Date(`${value}Z`).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB'];
  let value = bytes / 1024;
  let i = 0;
  while (value >= 1024 && i < units.length - 1) { value /= 1024; i += 1; }
  return `${value.toFixed(1)} ${units[i]}`;
}

const ACTIONS: Record<string, string> = {
  QUERY_AI: 'Question asked', AI_INVESTIGATION_RUN: 'Investigation run', VISUAL_INSPECTION: 'Picture inspected',
  USER_LOGIN: 'Signed in', USER_LOGOUT: 'Signed out', LOGIN_FAILED: 'Login failed', USER_REGISTER: 'Account requested',
  DOCUMENT_UPLOAD: 'Document uploaded', DOCUMENT_INDEX: 'Document indexed', DOCUMENT_DELETE: 'Document deleted',
  MACHINE_REGISTER: 'Machine registered', SENSOR_DATA_UPLOAD: 'Sensor data uploaded', BASELINE_SET: 'Baseline set',
  RECOMMENDATION_CREATED: 'Work proposed', RECOMMENDATION_APPROVED: 'Work approved', RECOMMENDATION_REJECTED: 'Work rejected',
  WORK_ORDER_UPDATE: 'Work order updated', USER_UPDATE: 'Account changed', USER_DEACTIVATE: 'Account deactivated', MODEL_CHANGE: 'Model changed',
  SYSTEM_SEED_DEMO: 'Demo data loaded',
};

/** QUERY_AI -> Question asked, MACHINE_REGISTER -> Machine register */
export function readable(code: string): string {
  const text = code.replace(/_/g, ' ').toLowerCase();
  return ACTIONS[code] ?? text.charAt(0).toUpperCase() + text.slice(1);
}

const WELCOME_SESSION_KEY = 'rowhouse_welcome_seen'

export function shouldShowWelcomeModal(): boolean {
  try {
    return window.sessionStorage.getItem(WELCOME_SESSION_KEY) !== '1'
  } catch {
    return false
  }
}

export function markWelcomeModalSeen(): void {
  try {
    window.sessionStorage.setItem(WELCOME_SESSION_KEY, '1')
  } catch {
    // Ignore storage access errors in restricted browsing modes
  }
}

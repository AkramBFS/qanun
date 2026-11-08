/**
 * API client utilities for communicating with the Jurideazor FastAPI backend.
 */

export async function getHealth() {
  const response = await fetch('/api/health')
  if (!response.ok) {
    throw new Error(`Failed to fetch health status: ${response.statusText}`)
  }
  return response.json()
}

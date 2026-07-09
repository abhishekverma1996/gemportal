/**
 * API Configuration Utility
 * Provides dynamic API base URL based on environment
 */

export function getApiBaseUrl(): string {
  // In development, use the proxy path
  if (import.meta.env.DEV) {
    return '/api';
  }
  
  // In production, use the actual backend URL
  // You can configure this via environment variables
  const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8001';
  return backendUrl;
}

export function getFullApiUrl(endpoint: string): string {
  const baseUrl = getApiBaseUrl();
  // Ensure endpoint starts with /
  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  return `${baseUrl}${cleanEndpoint}`;
}
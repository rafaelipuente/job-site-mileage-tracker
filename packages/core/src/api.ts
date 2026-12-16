/**
 * API client for the mileage tracker backend.
 */

import type { Position, SavedLocation, Workday, MileageTrackerConfig, ApiErrorCode } from './types';
import { MileageTrackerError } from './types';

const DEFAULT_BASE_URL = 'https://api.mileagetracker.com';

export class MileageTrackerApi {
  private baseUrl: string;
  private publishableKey: string;
  private getToken: () => Promise<string>;
  private onTokenExpired?: () => Promise<string>;
  private currentToken: string | null = null;

  constructor(config: MileageTrackerConfig) {
    this.baseUrl = config.baseUrl ?? DEFAULT_BASE_URL;
    this.publishableKey = config.publishableKey;
    this.getToken = config.getToken;
    this.onTokenExpired = config.onTokenExpired;
  }

  private async ensureToken(): Promise<string> {
    if (!this.currentToken) {
      this.currentToken = await this.getToken();
    }
    return this.currentToken;
  }

  private async request<T>(
    method: string,
    path: string,
    body?: unknown,
    retry = true
  ): Promise<T> {
    const token = await this.ensureToken();

    const response = await fetch(`${this.baseUrl}/v1/embed${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
        'X-Publishable-Key': this.publishableKey,
      },
      body: body ? JSON.stringify(body) : undefined,
    });

    if (response.status === 401 && retry && this.onTokenExpired) {
      this.currentToken = await this.onTokenExpired();
      return this.request(method, path, body, false);
    }

    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      const code = this.parseErrorCode(data, response.status);
      throw new MileageTrackerError(
        data.detail || data.message || 'Unknown error',
        code,
        response.status
      );
    }

    return response.json() as Promise<T>;
  }

  private parseErrorCode(data: Record<string, unknown>, status: number): ApiErrorCode {
    const detail = String(data.detail || '').toLowerCase();
    
    if (status === 401) return 'invalid_token';
    if (status === 403 && detail.includes('origin')) return 'origin_not_allowed';
    if (status === 403 && detail.includes('scope')) return 'scope_required';
    if (status === 422 && detail.includes('moving')) return 'moving_too_fast';
    if (status === 409) return 'duplicate_location';
    
    return 'unknown';
  }

  /** Start tracking for the day */
  async startTracking(position: Position): Promise<{ workday_id: string; stop_id: string }> {
    return this.request('POST', '/stops/start', {
      lat: position.lat,
      lng: position.lng,
      accuracy_m: position.accuracy_m,
    });
  }

  /** Stop tracking for the day */
  async stopTracking(stopId: string): Promise<void> {
    await this.request('POST', `/stops/${stopId}/stop`, {});
  }

  /** Get today's workday */
  async getToday(): Promise<Workday | null> {
    try {
      return await this.request<Workday>('GET', '/days/today');
    } catch (error) {
      if (error instanceof MileageTrackerError && error.status === 404) {
        return null;
      }
      throw error;
    }
  }

  /** Upload a batch of positions */
  async uploadPositions(
    workdayId: string,
    positions: Array<Position & { client_point_id: string }>
  ): Promise<{ created_count: number; dwell_locations: SavedLocation[] }> {
    return this.request('POST', '/positions/batch', {
      workday_id: workdayId,
      positions: positions.map((p) => ({
        lat: p.lat,
        lng: p.lng,
        accuracy_m: p.accuracy_m,
        speed_mps: p.speed_mps,
        recorded_at: p.recorded_at.toISOString(),
        client_point_id: p.client_point_id,
      })),
    });
  }

  /** Save current location manually */
  async saveLocation(position: Position): Promise<SavedLocation> {
    return this.request('POST', '/locations/save', {
      lat: position.lat,
      lng: position.lng,
      accuracy_m: position.accuracy_m,
      speed_mps: position.speed_mps,
    });
  }

  /** Get today's saved locations with drove-via */
  async getTodayLocations(): Promise<{
    locations: SavedLocation[];
    passed_addresses: Record<string, Array<{ address: string; recorded_at: string }>>;
  }> {
    return this.request('GET', '/days/today/locations');
  }

  /** Clear token cache (e.g., on logout) */
  clearToken(): void {
    this.currentToken = null;
  }
}

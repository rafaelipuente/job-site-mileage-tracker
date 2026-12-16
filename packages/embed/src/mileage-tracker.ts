/**
 * <mileage-tracker> Web Component
 * 
 * Usage:
 * <mileage-tracker
 *   publishable-key="pk_live_..."
 *   token-endpoint="/api/mileage-token"
 * ></mileage-tracker>
 */

import {
  MileageTracker,
  BrowserPositionProvider,
  type Position,
  type SavedLocation,
  type TrackingStatus,
  type SpeedStatus,
} from '@mileage-tracker/core';

const template = document.createElement('template');
template.innerHTML = `
  <style>
    :host {
      display: block;
      font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Segoe UI', Roboto, sans-serif;
      -webkit-font-smoothing: antialiased;
    }
    
    .container {
      background: white;
      border-radius: 16px;
      padding: 20px;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    }
    
    .status-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
    }
    
    .status-indicator {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    
    .status-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: #9ca3af;
    }
    
    .status-dot.tracking {
      background: #22c55e;
      animation: pulse 2s infinite;
    }
    
    @keyframes pulse {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.5; }
    }
    
    .status-text {
      font-size: 14px;
      color: #6b7280;
    }
    
    .speed-badge {
      font-size: 12px;
      padding: 4px 8px;
      border-radius: 9999px;
      background: #f3f4f6;
      color: #374151;
    }
    
    .speed-badge.moving {
      background: #fef3c7;
      color: #92400e;
    }
    
    .buttons {
      display: flex;
      gap: 12px;
      margin-bottom: 16px;
    }
    
    button {
      flex: 1;
      padding: 14px 20px;
      border: none;
      border-radius: 12px;
      font-size: 16px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s ease;
      -webkit-tap-highlight-color: transparent;
    }
    
    button:active {
      transform: scale(0.98);
    }
    
    button:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    
    .btn-start {
      background: #22c55e;
      color: white;
    }
    
    .btn-stop {
      background: #ef4444;
      color: white;
    }
    
    .btn-save {
      background: #3b82f6;
      color: white;
    }
    
    .btn-save.disabled {
      background: #9ca3af;
    }
    
    .address {
      font-size: 15px;
      color: #111827;
      padding: 12px;
      background: #f9fafb;
      border-radius: 8px;
      min-height: 44px;
    }
    
    .address.empty {
      color: #9ca3af;
    }
    
    /* Confirmation Modal */
    .modal-overlay {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.5);
      display: flex;
      align-items: flex-end;
      justify-content: center;
      z-index: 1000;
      padding: 16px;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.2s ease;
    }
    
    .modal-overlay.visible {
      opacity: 1;
      pointer-events: auto;
    }
    
    .modal {
      background: white;
      border-radius: 16px 16px 0 0;
      padding: 24px;
      width: 100%;
      max-width: 400px;
      transform: translateY(100%);
      transition: transform 0.3s ease;
      padding-bottom: max(24px, env(safe-area-inset-bottom));
    }
    
    .modal-overlay.visible .modal {
      transform: translateY(0);
    }
    
    .modal-title {
      font-size: 18px;
      font-weight: 600;
      margin-bottom: 8px;
      color: #111827;
    }
    
    .modal-message {
      font-size: 14px;
      color: #6b7280;
      margin-bottom: 24px;
    }
    
    .modal-buttons {
      display: flex;
      gap: 12px;
    }
    
    .modal-buttons button {
      padding: 14px;
      font-size: 16px;
    }
    
    .btn-cancel {
      background: #f3f4f6;
      color: #374151;
    }
    
    .btn-confirm {
      background: #ef4444;
      color: white;
    }
  </style>
  
  <div class="container">
    <div class="status-bar">
      <div class="status-indicator">
        <div class="status-dot"></div>
        <span class="status-text">Ready to track</span>
      </div>
      <span class="speed-badge" style="display: none;">0 mph</span>
    </div>
    
    <div class="buttons">
      <button class="btn-start" type="button">Start</button>
      <button class="btn-save disabled" type="button" disabled>Save Location</button>
    </div>
    
    <div class="address empty">Waiting for location...</div>
  </div>
  
  <div class="modal-overlay">
    <div class="modal">
      <div class="modal-title">End Tracking?</div>
      <div class="modal-message">Are you sure you want to stop tracking? Your current location will be saved.</div>
      <div class="modal-buttons">
        <button class="btn-cancel" type="button">Cancel</button>
        <button class="btn-confirm" type="button">End Tracking</button>
      </div>
    </div>
  </div>
`;

export class MileageTrackerElement extends HTMLElement {
  private tracker: MileageTracker | null = null;
  private shadow: ShadowRoot;
  private isTracking = false;
  
  static get observedAttributes() {
    return ['publishable-key', 'token-endpoint', 'base-url', 'confirm-stop'];
  }

  constructor() {
    super();
    this.shadow = this.attachShadow({ mode: 'open' });
    this.shadow.appendChild(template.content.cloneNode(true));
    this.setupEventListeners();
  }

  connectedCallback() {
    this.initTracker();
  }

  disconnectedCallback() {
    this.tracker?.destroy();
  }

  attributeChangedCallback() {
    this.initTracker();
  }

  private get publishableKey(): string | null {
    return this.getAttribute('publishable-key');
  }

  private get tokenEndpoint(): string | null {
    return this.getAttribute('token-endpoint');
  }

  private get baseUrl(): string | null {
    return this.getAttribute('base-url');
  }

  private get shouldConfirmStop(): boolean {
    return this.getAttribute('confirm-stop') !== 'false';
  }

  private setupEventListeners() {
    const startBtn = this.shadow.querySelector('.btn-start') as HTMLButtonElement;
    const saveBtn = this.shadow.querySelector('.btn-save') as HTMLButtonElement;
    const cancelBtn = this.shadow.querySelector('.btn-cancel') as HTMLButtonElement;
    const confirmBtn = this.shadow.querySelector('.btn-confirm') as HTMLButtonElement;
    const overlay = this.shadow.querySelector('.modal-overlay') as HTMLElement;

    startBtn?.addEventListener('click', () => this.handleStartStop());
    saveBtn?.addEventListener('click', () => this.handleSave());
    cancelBtn?.addEventListener('click', () => this.hideModal());
    confirmBtn?.addEventListener('click', () => this.handleConfirmStop());
    overlay?.addEventListener('click', (e) => {
      if (e.target === overlay) this.hideModal();
    });
  }

  private async initTracker() {
    if (!this.publishableKey || !this.tokenEndpoint) return;
    
    this.tracker?.destroy();

    this.tracker = new MileageTracker({
      publishableKey: this.publishableKey,
      baseUrl: this.baseUrl || undefined,
      getToken: async () => {
        const res = await fetch(this.tokenEndpoint!, { credentials: 'include' });
        const data = await res.json();
        return data.token || data.embed_token;
      },
      positionProvider: new BrowserPositionProvider(),
    });

    this.tracker.on('statusChange', (status) => this.updateStatus(status));
    this.tracker.on('speedChange', (speed) => this.updateSpeed(speed));
    this.tracker.on('position', (pos) => this.updateAddress(pos));
    this.tracker.on('locationSaved', (loc) => this.handleLocationSaved(loc));
  }

  private async handleStartStop() {
    if (!this.tracker) return;

    if (this.isTracking) {
      if (this.shouldConfirmStop) {
        this.showModal();
      } else {
        await this.stopTracking();
      }
    } else {
      await this.startTracking();
    }
  }

  private async startTracking() {
    const btn = this.shadow.querySelector('.btn-start') as HTMLButtonElement;
    btn.disabled = true;
    btn.textContent = 'Starting...';

    try {
      await this.tracker?.startTracking();
      this.isTracking = true;
      this.dispatchEvent(new CustomEvent('tracking-started'));
    } catch (error) {
      console.error('Failed to start tracking:', error);
      this.dispatchEvent(new CustomEvent('error', { detail: error }));
    }
  }

  private async stopTracking() {
    const btn = this.shadow.querySelector('.btn-start') as HTMLButtonElement;
    btn.disabled = true;
    btn.textContent = 'Stopping...';

    try {
      await this.tracker?.stopTracking();
      this.isTracking = false;
      this.dispatchEvent(new CustomEvent('tracking-stopped'));
    } catch (error) {
      console.error('Failed to stop tracking:', error);
      this.dispatchEvent(new CustomEvent('error', { detail: error }));
    }
  }

  private async handleSave() {
    const btn = this.shadow.querySelector('.btn-save') as HTMLButtonElement;
    if (btn.disabled) return;

    btn.disabled = true;
    btn.textContent = 'Saving...';

    try {
      const location = await this.tracker?.saveLocation();
      this.dispatchEvent(new CustomEvent('location-saved', { detail: location }));
      btn.textContent = 'Saved!';
      setTimeout(() => {
        btn.textContent = 'Save Location';
        btn.disabled = false;
      }, 1500);
    } catch (error: unknown) {
      console.error('Failed to save location:', error);
      const errorObj = error as { code?: string };
      if (errorObj?.code === 'moving_too_fast') {
        this.dispatchEvent(new CustomEvent('speed-blocked'));
        btn.textContent = 'Too Fast!';
      } else {
        btn.textContent = 'Failed';
        this.dispatchEvent(new CustomEvent('error', { detail: error }));
      }
      setTimeout(() => {
        btn.textContent = 'Save Location';
        btn.disabled = false;
      }, 2000);
    }
  }

  private showModal() {
    const overlay = this.shadow.querySelector('.modal-overlay') as HTMLElement;
    overlay?.classList.add('visible');
  }

  private hideModal() {
    const overlay = this.shadow.querySelector('.modal-overlay') as HTMLElement;
    overlay?.classList.remove('visible');
  }

  private async handleConfirmStop() {
    this.hideModal();
    await this.stopTracking();
  }

  private updateStatus(status: TrackingStatus) {
    const dot = this.shadow.querySelector('.status-dot') as HTMLElement;
    const text = this.shadow.querySelector('.status-text') as HTMLElement;
    const btn = this.shadow.querySelector('.btn-start') as HTMLButtonElement;
    const saveBtn = this.shadow.querySelector('.btn-save') as HTMLButtonElement;

    dot?.classList.toggle('tracking', status === 'tracking');
    
    const statusTexts: Record<TrackingStatus, string> = {
      idle: 'Ready to track',
      starting: 'Starting...',
      tracking: 'Tracking',
      stopping: 'Stopping...',
      error: 'Error',
    };
    
    if (text) text.textContent = statusTexts[status];

    btn.disabled = status === 'starting' || status === 'stopping';
    btn.textContent = status === 'tracking' ? 'Stop' : 'Start';
    btn.classList.toggle('btn-start', status !== 'tracking');
    btn.classList.toggle('btn-stop', status === 'tracking');

    saveBtn.disabled = status !== 'tracking';
    saveBtn.classList.toggle('disabled', status !== 'tracking');
  }

  private updateSpeed(speed: SpeedStatus) {
    const badge = this.shadow.querySelector('.speed-badge') as HTMLElement;
    const saveBtn = this.shadow.querySelector('.btn-save') as HTMLButtonElement;
    
    if (speed.speedMph !== null) {
      badge.style.display = 'inline';
      badge.textContent = `${speed.speedMph.toFixed(0)} mph`;
      badge.classList.toggle('moving', speed.isMoving);
    } else {
      badge.style.display = 'none';
    }

    if (this.isTracking) {
      saveBtn.disabled = !speed.canSave;
      saveBtn.classList.toggle('disabled', !speed.canSave);
    }
  }

  private updateAddress(position: Position) {
    const addressEl = this.shadow.querySelector('.address') as HTMLElement;
    addressEl.classList.remove('empty');
    addressEl.textContent = `${position.lat.toFixed(6)}, ${position.lng.toFixed(6)}`;
  }

  private handleLocationSaved(location: SavedLocation) {
    const addressEl = this.shadow.querySelector('.address') as HTMLElement;
    addressEl.textContent = location.address;
  }
}

if (typeof customElements !== 'undefined' && !customElements.get('mileage-tracker')) {
  customElements.define('mileage-tracker', MileageTrackerElement);
}

export default MileageTrackerElement;

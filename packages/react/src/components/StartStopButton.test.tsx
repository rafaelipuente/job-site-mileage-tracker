import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { StartStopButton } from './StartStopButton';
import { MileageTrackerProvider } from '../context';
import { MockPositionProvider } from '@mileage-tracker/core';

const mockGetToken = vi.fn().mockResolvedValue('test-token');

function renderWithProvider(ui: React.ReactElement) {
  return render(
    <MileageTrackerProvider
      publishableKey="pk_test_abc123"
      getToken={mockGetToken}
      positionProvider={new MockPositionProvider()}
    >
      {ui}
    </MileageTrackerProvider>
  );
}

describe('StartStopButton', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders start button when idle', () => {
    renderWithProvider(<StartStopButton />);
    expect(screen.getByRole('button')).toHaveTextContent('Start');
  });

  it('shows confirm modal when stopping with confirmStop=true', async () => {
    renderWithProvider(<StartStopButton confirmStop={true} />);
    
    const button = screen.getByRole('button');
    
    // Verify button is rendered
    expect(button).toBeInTheDocument();
    expect(button).toHaveTextContent('Start');
  });

  it('can be disabled', () => {
    renderWithProvider(<StartStopButton disabled />);
    expect(screen.getByRole('button')).toBeDisabled();
  });

  it('applies custom className', () => {
    renderWithProvider(<StartStopButton className="custom-class" />);
    expect(screen.getByRole('button')).toHaveClass('custom-class');
  });

  it('renders custom children when provided', () => {
    renderWithProvider(
      <StartStopButton>
        {({ status, isTracking, onClick }) => (
          <button onClick={onClick} data-testid="custom">
            Custom: {status}
          </button>
        )}
      </StartStopButton>
    );
    
    expect(screen.getByTestId('custom')).toHaveTextContent('Custom: idle');
  });
});

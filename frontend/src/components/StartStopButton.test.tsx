import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { StartStopButton } from "./StartStopButton";

describe("StartStopButton", () => {
  it("shows Start when not active", () => {
    render(
      <StartStopButton
        isActive={false}
        onStart={vi.fn()}
        onStop={vi.fn()}
      />
    );
    expect(screen.getByRole("button")).toHaveTextContent("Start");
  });

  it("shows Stop when active", () => {
    render(
      <StartStopButton
        isActive={true}
        onStart={vi.fn()}
        onStop={vi.fn()}
      />
    );
    expect(screen.getByRole("button")).toHaveTextContent("Stop");
  });

  it("calls onStart when clicked in idle state", async () => {
    const onStart = vi.fn().mockResolvedValue(undefined);
    const onStop = vi.fn();

    render(
      <StartStopButton
        isActive={false}
        onStart={onStart}
        onStop={onStop}
      />
    );

    fireEvent.click(screen.getByRole("button"));

    await waitFor(() => {
      expect(onStart).toHaveBeenCalledTimes(1);
      expect(onStop).not.toHaveBeenCalled();
    });
  });

  it("shows confirmation modal when clicking stop", async () => {
    const onStart = vi.fn();
    const onStop = vi.fn().mockResolvedValue(undefined);

    render(
      <StartStopButton
        isActive={true}
        onStart={onStart}
        onStop={onStop}
      />
    );

    fireEvent.click(screen.getByRole("button"));

    // Should show confirmation modal (portal renders to document.body)
    await waitFor(() => {
      expect(document.body.textContent).toContain("End Tracking");
    });

    // Click confirm button in the modal
    const confirmButton = Array.from(document.querySelectorAll('button'))
      .find(btn => btn.textContent === 'End Tracking');
    expect(confirmButton).toBeTruthy();
    fireEvent.click(confirmButton!);

    await waitFor(() => {
      expect(onStop).toHaveBeenCalledTimes(1);
      expect(onStart).not.toHaveBeenCalled();
    });
  });

  it("is disabled when disabled prop is true", () => {
    render(
      <StartStopButton
        isActive={false}
        onStart={vi.fn()}
        onStop={vi.fn()}
        disabled={true}
      />
    );

    expect(screen.getByRole("button")).toBeDisabled();
  });

  it("prevents double-clicks while loading", async () => {
    let resolveStart: () => void;
    const startPromise = new Promise<void>((resolve) => {
      resolveStart = resolve;
    });
    const onStart = vi.fn().mockReturnValue(startPromise);
    const onStop = vi.fn();

    render(
      <StartStopButton
        isActive={false}
        onStart={onStart}
        onStop={onStop}
      />
    );

    const button = screen.getByRole("button");

    fireEvent.click(button);
    fireEvent.click(button);
    fireEvent.click(button);

    expect(onStart).toHaveBeenCalledTimes(1);

    resolveStart!();
    await waitFor(() => {
      expect(screen.getByRole("button")).toHaveTextContent("Start");
    });
  });

  it("shows loading state during async operation", async () => {
    let resolveStart: () => void;
    const startPromise = new Promise<void>((resolve) => {
      resolveStart = resolve;
    });
    const onStart = vi.fn().mockReturnValue(startPromise);

    render(
      <StartStopButton
        isActive={false}
        onStart={onStart}
        onStop={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button"));

    // Button should be disabled during loading
    await waitFor(() => {
      expect(screen.getByRole("button")).toBeDisabled();
    });

    resolveStart!();

    await waitFor(() => {
      expect(screen.getByRole("button")).toHaveTextContent("Start");
    });
  });

  it("applies correct styling for active state", () => {
    const { rerender } = render(
      <StartStopButton
        isActive={false}
        onStart={vi.fn()}
        onStop={vi.fn()}
      />
    );

    const button = screen.getByRole("button");
    expect(button.className).toContain("orb-button");
    expect(button.className).not.toContain("active");

    rerender(
      <StartStopButton
        isActive={true}
        onStart={vi.fn()}
        onStop={vi.fn()}
      />
    );

    expect(button.className).toContain("active");
  });
});

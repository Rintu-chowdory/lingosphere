import { describe, expect, it, vi } from "vitest";
import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ToastProvider, useToast } from "./Toast";

function Trigger() {
  const { push } = useToast();
  return (
    <button onClick={() => push("Saved!", "success")}>save</button>
  );
}

describe("ToastProvider", () => {
  it("shows and dismisses a toast", async () => {
    const user = userEvent.setup();
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>
    );

    expect(screen.queryByText("Saved!")).toBeNull();
    await user.click(screen.getByText("save"));
    expect(await screen.findByText("Saved!")).toBeInTheDocument();

    await user.click(screen.getByText("Saved!"));
    expect(screen.queryByText("Saved!")).toBeNull();
  });

  it("auto-dismisses after the timeout", () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>
    );
    fireEvent.click(screen.getByText("save"));
    expect(screen.getByText("Saved!")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(screen.queryByText("Saved!")).toBeNull();
    vi.useRealTimers();
  });
});

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import LiveEyeTrackingWidget from "./LiveEyeTrackingWidget";

describe("LiveEyeTrackingWidget", () => {
  it("renders all directional, not_detected, and unavailable states with pupil transforms", () => {
    const gazeVectorRef = { current: { x: 0, y: 0 } };
    const { container, rerender } = render(
      <LiveEyeTrackingWidget gazeState="center" gazeVectorRef={gazeVectorRef} />,
    );
    expect(screen.getByText("Looking at screen")).toBeInTheDocument();
    expect(container.querySelector(".eye-widget--active")).toBeInTheDocument();

    gazeVectorRef.current = { x: -0.8, y: 0 };
    rerender(<LiveEyeTrackingWidget gazeState="left" gazeVectorRef={gazeVectorRef} />);
    expect(screen.getByText("Looking left")).toBeInTheDocument();
    expect(container.querySelector(".eye-widget--away")).toBeInTheDocument();
    expect(container.querySelector(".eye-widget__pupil-group")?.style.transform).toContain("translate(-3.36px");

    gazeVectorRef.current = { x: 0.8, y: 0 };
    rerender(<LiveEyeTrackingWidget gazeState="right" gazeVectorRef={gazeVectorRef} />);
    expect(screen.getByText("Looking right")).toBeInTheDocument();

    gazeVectorRef.current = { x: 0, y: 0.9 };
    rerender(<LiveEyeTrackingWidget gazeState="down" gazeVectorRef={gazeVectorRef} />);
    expect(screen.getByText("Looking down")).toBeInTheDocument();
    expect(container.querySelector(".eye-widget__pupil-group")?.style.transform).toContain("translate(0px, 3.78px)");

    rerender(<LiveEyeTrackingWidget gazeState="not_detected" gazeVectorRef={gazeVectorRef} />);
    expect(screen.getByText("Eyes not detected")).toBeInTheDocument();
    expect(container.querySelector(".eye-widget__eye-off")).toBeInTheDocument();

    rerender(<LiveEyeTrackingWidget gazeState="unavailable" gazeVectorRef={gazeVectorRef} />);
    expect(screen.getByText("Tracking unavailable")).toBeInTheDocument();
    expect(container.querySelector(".eye-widget--unavailable")).toBeInTheDocument();
  });

  it("toggles the expandable tracking detail panel", async () => {
    const user = userEvent.setup();
    render(
      <LiveEyeTrackingWidget
        gazeState="center"
        gazeVectorRef={{ current: { x: 0, y: 0 } }}
        details={{
          trackingStatus: "Eye tracking active",
          gazeDirectionLabel: "Looking toward screen",
          faceDetection: "Face detected",
          irisQuality: "96%",
        }}
      />,
    );

    expect(screen.queryByRole("region", { name: "Eye tracking details" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Looking at screen/i }));
    expect(screen.getByRole("region", { name: "Eye tracking details" })).toBeInTheDocument();
    expect(screen.getByText("96%")).toBeInTheDocument();
  });
});

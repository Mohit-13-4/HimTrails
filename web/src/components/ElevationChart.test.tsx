import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ElevationChart } from "./ElevationChart";

const PROFILE: [number, number][] = [
  [0, 2000],
  [500, 2100],
  [1000, 2400],
  [1500, 2300],
  [2000, 2500],
];

function chart(onHover = vi.fn()) {
  render(<ElevationChart profile={PROFILE} onHover={onHover} />);
  const svg = screen.getByRole("img");
  svg.getBoundingClientRect = () => ({ left: 100, width: 400 }) as DOMRect;
  return { svg, onHover };
}

describe("ElevationChart", () => {
  it("summarises the profile", () => {
    chart();
    expect(screen.getByRole("img")).toHaveAccessibleName(/from 2,000 m to 2,500 m/);
    expect(screen.getByText("2,000 m to 2,500 m")).toBeInTheDocument();
    expect(screen.getByText("2.0 km")).toBeInTheDocument();
  });

  it("reads out the nearest sample under the pointer", () => {
    const { svg, onHover } = chart();
    fireEvent.pointerMove(svg, { clientX: 300 }); // halfway across
    expect(screen.getByTestId("chart-readout")).toHaveTextContent("1.0 km · 2,400 m");
    expect(onHover).toHaveBeenLastCalledWith(1000);

    fireEvent.pointerMove(svg, { clientX: 9999 }); // past the end
    expect(onHover).toHaveBeenLastCalledWith(2000);
  });

  it("clears the readout when the pointer leaves", () => {
    const { svg, onHover } = chart();
    fireEvent.pointerMove(svg, { clientX: 150 });
    fireEvent.pointerLeave(svg);
    expect(screen.queryByTestId("chart-readout")).not.toBeInTheDocument();
    expect(onHover).toHaveBeenLastCalledWith(null);
  });
});

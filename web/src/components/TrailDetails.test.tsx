import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { detail, HAMTA, UNNAMED } from "../test/fixtures";
import { TrailDetails } from "./TrailDetails";

describe("TrailDetails", () => {
  it("shows the trail's figures, routes and links", async () => {
    const onClose = vi.fn();
    render(<TrailDetails trail={detail(HAMTA)} onClose={onClose} onHoverDistance={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Hamta Pass Trek" })).toBeInTheDocument();
    expect(screen.getByText("Part of Hampta Pass")).toBeInTheDocument();
    expect(screen.getByText("Very hard")).toBeInTheDocument();
    expect(screen.getByText("16 km")).toBeInTheDocument();
    expect(screen.getByText("1,735 m")).toBeInTheDocument();
    expect(screen.getByText("4,295 m")).toBeInTheDocument();
    expect(screen.getByText("54%")).toBeInTheDocument();
    expect(screen.getByText("T2 · Mountain hiking")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Download GPX" })).toHaveAttribute(
      "href",
      "/api/trails/63521811/gpx",
    );
    expect(screen.getByRole("link", { name: "View on OpenStreetMap" })).toHaveAttribute(
      "href",
      "https://www.openstreetmap.org/way/63521811",
    );
    expect(screen.getByRole("img", { name: /Elevation profile/ })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "← All trails" }));
    expect(onClose).toHaveBeenCalled();
  });

  it("copes with a trail without elevation or a name", () => {
    const trail = detail(UNNAMED, { profile: null, max_grade_pct: null, sac_scale: null });
    render(<TrailDetails trail={trail} onClose={vi.fn()} onHoverDistance={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Unnamed track" })).toBeInTheDocument();
    expect(screen.getByText("Not rated")).toBeInTheDocument();
    expect(screen.getByText("No elevation data for this trail.")).toBeInTheDocument();
    expect(screen.queryByText("Hiking scale")).not.toBeInTheDocument();
  });
});

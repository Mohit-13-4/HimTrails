import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { CHANSHAL, SPRING } from "../test/fixtures";
import { PlaceDetails } from "./PlaceDetails";

describe("PlaceDetails", () => {
  it("shows the description, with its source and license", () => {
    render(<PlaceDetails place={CHANSHAL} onClose={() => {}} />);
    expect(screen.getByRole("heading", { name: "Chansal peak" })).toBeInTheDocument();
    expect(screen.getByText("Peak")).toBeInTheDocument();
    expect(screen.getByText("4,020 m")).toBeInTheDocument();
    expect(screen.getByText("The pass sits atop Chanshal Peak.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Chanshal Pass" })).toHaveAttribute(
      "href",
      "https://en.wikipedia.org/wiki/Chanshal_Pass",
    );
    expect(screen.getByRole("link", { name: "CC BY-SA 4.0" })).toHaveAttribute(
      "href",
      "https://creativecommons.org/licenses/by-sa/4.0/",
    );
  });

  it("leaves the description empty when there is none", () => {
    render(<PlaceDetails place={SPRING} onClose={() => {}} />);
    expect(screen.getByRole("heading", { name: "Unnamed water source" })).toBeInTheDocument();
    expect(screen.queryByText(/Wikipedia/)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View on OpenStreetMap" })).toBeInTheDocument();
  });

  it("can be closed", async () => {
    const onClose = vi.fn();
    render(<PlaceDetails place={SPRING} onClose={onClose} />);
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledOnce();
  });
});

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { HAMTA, UNNAMED } from "../test/fixtures";
import { TrailList } from "./TrailList";

const props = {
  items: [],
  total: null,
  searching: false,
  hasPlaces: false,
  loading: false,
  error: null,
  onSelect: vi.fn(),
  onHighlight: vi.fn(),
  onLoadMore: vi.fn(),
};

describe("TrailList", () => {
  it("waits for the first answer before saying nothing matches", () => {
    const { rerender } = render(<TrailList {...props} />);
    expect(screen.getByText("Looking for trails…")).toBeInTheDocument();
    rerender(<TrailList {...props} total={0} />);
    expect(screen.getByText(/No trails here match/)).toBeInTheDocument();
  });

  it("says when a search matches trails, or suggests what to try", () => {
    const { rerender } = render(<TrailList {...props} items={[HAMTA]} total={1} searching />);
    expect(screen.getByText("1 trail match")).toBeInTheDocument();
    rerender(<TrailList {...props} total={0} searching hasPlaces />);
    expect(screen.getByText(/Pick a place above/)).toBeInTheDocument();
    rerender(<TrailList {...props} total={0} searching />);
    expect(screen.getByText(/No trails or places match/)).toBeInTheDocument();
  });

  it("shows each trail with its route, difficulty and figures", () => {
    render(<TrailList {...props} items={[HAMTA, UNNAMED]} total={2} />);
    expect(screen.getByText("2 trails in this area")).toBeInTheDocument();
    expect(screen.getByText("Hampta Pass")).toBeInTheDocument();
    expect(screen.getByText("↗ 1,735 m")).toBeInTheDocument();
    expect(screen.getByText("Not rated")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Show more/ })).not.toBeInTheDocument();
  });

  it("highlights a trail on hover and loads more on request", async () => {
    const onHighlight = vi.fn();
    const onLoadMore = vi.fn();
    render(
      <TrailList
        {...props}
        items={[HAMTA]}
        total={1234}
        onHighlight={onHighlight}
        onLoadMore={onLoadMore}
      />,
    );
    await userEvent.hover(screen.getByText("Hamta Pass Trek"));
    expect(onHighlight).toHaveBeenLastCalledWith(HAMTA.id);
    await userEvent.unhover(screen.getByText("Hamta Pass Trek"));
    expect(onHighlight).toHaveBeenLastCalledWith(null);
    await userEvent.click(screen.getByRole("button", { name: "Show more (1,233 left)" }));
    expect(onLoadMore).toHaveBeenCalled();
  });

  it("shows errors", () => {
    render(<TrailList {...props} error="Can't reach the HimTrails API. Is it running?" />);
    expect(screen.getByText(/Can't reach/)).toBeInTheDocument();
  });
});

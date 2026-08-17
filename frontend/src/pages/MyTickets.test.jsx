/** The customer's ticket list, including paging (B2). */

import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithRouter } from "../test/helpers";

vi.mock("../lib/api", () => ({
  api: { tickets: vi.fn() },
  downloadAttachment: vi.fn(),
}));

const { api } = await import("../lib/api");
const { default: MyTickets } = await import("./MyTickets");
const { PAGE_SIZE } = await import("../lib/usePagedTickets");

const ticket = (id) => ({
  id,
  subject: `ticket ${id}`,
  status: "IN_PROGRESS",
  priority: "high",
  created_at: "2026-08-15T14:43:32Z",
  updated_at: "2026-08-15T14:43:32Z",
  category: { id: 3, name: "Delivery / shipping" },
  requester: { id: 1, name: "Casey", email: "c@example.com", role: "customer" },
});

/** The API returns a page plus the full match count. */
const page = (items, total = items.length) => ({ items, total });

beforeEach(() => vi.clearAllMocks());

describe("MyTickets", () => {
  it("asks only for tickets the signed-in user raised", async () => {
    // Regression: this page used the unfiltered list, which returns the whole
    // queue for staff — so an admin's "My tickets" showed everyone's tickets.
    api.tickets.mockResolvedValue(page([]));
    renderWithRouter(<MyTickets />);

    await waitFor(() => expect(api.tickets).toHaveBeenCalled());
    expect(api.tickets.mock.calls[0][0]).toContain("raised_by_me=true");
  });

  it("requests a bounded page rather than the whole list", async () => {
    api.tickets.mockResolvedValue(page([]));
    renderWithRouter(<MyTickets />);

    await waitFor(() => expect(api.tickets).toHaveBeenCalled());
    const query = api.tickets.mock.calls[0][0];
    expect(query).toContain(`limit=${PAGE_SIZE}`);
    expect(query).toContain("offset=0");
  });

  it("lists tickets with their status and priority", async () => {
    api.tickets.mockResolvedValue(page([ticket(4)]));
    renderWithRouter(<MyTickets />);

    expect(await screen.findByText("ticket 4")).toBeInTheDocument();
    expect(screen.getByText("In progress")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
  });

  it("points a first-time user at the form instead of showing an empty table", async () => {
    api.tickets.mockResolvedValue(page([]));
    renderWithRouter(<MyTickets />);

    expect(await screen.findByText(/haven’t raised any tickets/i)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows an error rather than an empty list when loading fails", async () => {
    api.tickets.mockRejectedValue(new Error("Your session has expired"));
    renderWithRouter(<MyTickets />);

    expect(await screen.findByText(/session has expired/i)).toBeInTheDocument();
  });

  describe("paging", () => {
    it("reports how much of the total is on screen", async () => {
      api.tickets.mockResolvedValue(page([ticket(1), ticket(2)], 57));
      renderWithRouter(<MyTickets />);

      expect(await screen.findByText(/showing 2 of 57/i)).toBeInTheDocument();
    });

    it("appends the next page instead of replacing the current one", async () => {
      const user = userEvent.setup();
      api.tickets
        .mockResolvedValueOnce(page([ticket(1), ticket(2)], 4))
        .mockResolvedValueOnce(page([ticket(3), ticket(4)], 4));

      renderWithRouter(<MyTickets />);
      expect(await screen.findByText("ticket 1")).toBeInTheDocument();

      await user.click(screen.getByRole("button", { name: /load more/i }));

      // The first page is still there, with the second appended.
      await waitFor(() => expect(screen.getByText("ticket 4")).toBeInTheDocument());
      const rows = within(screen.getByRole("table")).getAllByRole("row");
      expect(rows).toHaveLength(5); // header + 4
      expect(api.tickets.mock.calls[1][0]).toContain(`offset=${PAGE_SIZE}`);
    });

    it("hides the button once everything is shown", async () => {
      api.tickets.mockResolvedValue(page([ticket(1), ticket(2)], 2));
      renderWithRouter(<MyTickets />);

      expect(await screen.findByText(/showing 2 of 2/i)).toBeInTheDocument();
      expect(
        screen.queryByRole("button", { name: /load more/i })
      ).not.toBeInTheDocument();
    });

    it("shows nothing about paging when there are no tickets", async () => {
      api.tickets.mockResolvedValue(page([]));
      renderWithRouter(<MyTickets />);

      await screen.findByText(/haven’t raised any tickets/i);
      expect(screen.queryByText(/showing/i)).not.toBeInTheDocument();
    });
  });
});

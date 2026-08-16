/** The customer's ticket list. */

import { screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithRouter } from "../test/helpers";

vi.mock("../lib/api", () => ({
  api: { tickets: vi.fn() },
  downloadAttachment: vi.fn(),
}));

const { api } = await import("../lib/api");
const { default: MyTickets } = await import("./MyTickets");

beforeEach(() => vi.clearAllMocks());

describe("MyTickets", () => {
  it("asks only for tickets the signed-in user raised", async () => {
    // Regression: this page used the unfiltered list, which returns the whole
    // queue for staff — so an admin's "My tickets" showed everyone's tickets.
    api.tickets.mockResolvedValue([]);
    renderWithRouter(<MyTickets />);

    await waitFor(() => expect(api.tickets).toHaveBeenCalled());
    expect(api.tickets).toHaveBeenCalledWith("?raised_by_me=true");
  });

  it("lists tickets with their status and priority", async () => {
    api.tickets.mockResolvedValue([
      {
        id: 4,
        subject: "Package never arrived",
        status: "IN_PROGRESS",
        priority: "high",
        created_at: "2026-08-15T14:43:32Z",
        updated_at: "2026-08-15T14:43:32Z",
        category: { id: 3, name: "Delivery / shipping" },
        requester: { id: 1, name: "Casey", email: "c@example.com", role: "customer" },
      },
    ]);
    renderWithRouter(<MyTickets />);

    expect(await screen.findByText("Package never arrived")).toBeInTheDocument();
    expect(screen.getByText("In progress")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
  });

  it("points a first-time user at the form instead of showing an empty table", async () => {
    api.tickets.mockResolvedValue([]);
    renderWithRouter(<MyTickets />);

    expect(await screen.findByText(/haven’t raised any tickets/i)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows an error rather than an empty list when loading fails", async () => {
    api.tickets.mockRejectedValue(new Error("Your session has expired"));
    renderWithRouter(<MyTickets />);

    expect(await screen.findByText(/session has expired/i)).toBeInTheDocument();
  });
});

/** Support queue: tab filters and paging (B2). */

import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithRouter } from "../test/helpers";

let currentUser = { isAdmin: true, isStaff: true };

vi.mock("../context/auth", () => ({ useAuth: () => currentUser }));
vi.mock("../lib/api", () => ({
  api: { tickets: vi.fn() },
  downloadAttachment: vi.fn(),
}));

const { api } = await import("../lib/api");
const { default: AdminQueue } = await import("./AdminQueue");
const { PAGE_SIZE } = await import("../lib/usePagedTickets");

const ticket = (id, overrides = {}) => ({
  id,
  subject: `ticket ${id}`,
  status: "NEW",
  priority: null,
  created_at: "2026-08-15T14:43:32Z",
  updated_at: "2026-08-15T14:43:32Z",
  category: { id: 3, name: "Delivery / shipping" },
  requester: { id: 1, name: "Casey", email: "c@example.com", role: "customer" },
  team: null,
  assignee: null,
  ...overrides,
});

const page = (items, total = items.length) => ({ items, total });

beforeEach(() => {
  vi.clearAllMocks();
  currentUser = { isAdmin: true, isStaff: true };
});

describe("AdminQueue", () => {
  it("opens on the triage queue for an admin", async () => {
    api.tickets.mockResolvedValue(page([ticket(1)]));
    renderWithRouter(<AdminQueue />);

    await waitFor(() => expect(api.tickets).toHaveBeenCalled());
    expect(api.tickets.mock.calls[0][0]).toContain("untriaged=true");
  });

  it("opens on their own work for a non-admin agent", async () => {
    currentUser = { isAdmin: false, isStaff: true };
    api.tickets.mockResolvedValue(page([]));
    renderWithRouter(<AdminQueue />);

    await waitFor(() => expect(api.tickets).toHaveBeenCalled());
    expect(api.tickets.mock.calls[0][0]).toContain("mine=true");
  });

  it("switches the filter when a tab is chosen", async () => {
    const user = userEvent.setup();
    api.tickets.mockResolvedValue(page([ticket(1)]));
    renderWithRouter(<AdminQueue />);
    await screen.findByText("ticket 1");

    await user.click(screen.getByRole("button", { name: /all tickets/i }));

    await waitFor(() => {
      const last = api.tickets.mock.calls.at(-1)[0];
      expect(last).not.toContain("untriaged");
      expect(last).not.toContain("mine=true");
    });
  });

  it("does not carry one tab's rows into another", async () => {
    const user = userEvent.setup();
    api.tickets
      .mockResolvedValueOnce(page([ticket(1, { subject: "needs triage" })]))
      .mockResolvedValueOnce(page([ticket(9, { subject: "assigned to me" })]));

    renderWithRouter(<AdminQueue />);
    await screen.findByText("needs triage");

    await user.click(screen.getByRole("button", { name: /assigned to me/i }));

    expect(await screen.findByText("assigned to me")).toBeInTheDocument();
    expect(screen.queryByText("needs triage")).not.toBeInTheDocument();
  });

  it("requests a bounded page", async () => {
    api.tickets.mockResolvedValue(page([]));
    renderWithRouter(<AdminQueue />);

    await waitFor(() => expect(api.tickets).toHaveBeenCalled());
    expect(api.tickets.mock.calls[0][0]).toContain(`limit=${PAGE_SIZE}`);
  });

  it("appends the next page and reports the total", async () => {
    const user = userEvent.setup();
    api.tickets
      .mockResolvedValueOnce(page([ticket(1), ticket(2)], 4))
      .mockResolvedValueOnce(page([ticket(3), ticket(4)], 4));

    renderWithRouter(<AdminQueue />);
    expect(await screen.findByText(/showing 2 of 4/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /load more/i }));

    await waitFor(() => expect(screen.getByText("ticket 4")).toBeInTheDocument());
    expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(5);
    expect(await screen.findByText(/showing 4 of 4/i)).toBeInTheDocument();
  });

  it("goes back to page one when the tab changes", async () => {
    const user = userEvent.setup();
    api.tickets.mockResolvedValue(page([ticket(1)], 100));
    renderWithRouter(<AdminQueue />);
    await screen.findByText("ticket 1");

    await user.click(screen.getByRole("button", { name: /load more/i }));
    await waitFor(() =>
      expect(api.tickets.mock.calls.at(-1)[0]).toContain(`offset=${PAGE_SIZE}`)
    );

    await user.click(screen.getByRole("button", { name: /all tickets/i }));

    await waitFor(() => expect(api.tickets.mock.calls.at(-1)[0]).toContain("offset=0"));
  });

  it("shows an empty state rather than a bare table", async () => {
    api.tickets.mockResolvedValue(page([]));
    renderWithRouter(<AdminQueue />);

    expect(await screen.findByText(/nothing here/i)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("surfaces a load failure", async () => {
    api.tickets.mockRejectedValue(new Error("Your session has expired"));
    renderWithRouter(<AdminQueue />);

    expect(await screen.findByText(/session has expired/i)).toBeInTheDocument();
  });
});

/**
 * Triage form and agent workspace (RULES.md T11).
 *
 * This is where a human does the classification the whole system depends on.
 * A silent break here mis-routes tickets rather than losing them, which is
 * worse: nobody notices.
 */

import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AGENTS, CATEGORIES, TEAMS, makeTicket, renderAtTicket } from "../test/helpers";

let currentUser = { isAdmin: true, isStaff: true };

vi.mock("../context/auth", () => ({ useAuth: () => currentUser }));

vi.mock("../lib/api", () => ({
  api: {
    ticket: vi.fn(),
    categories: vi.fn(),
    teams: vi.fn(),
    agents: vi.fn(),
    triage: vi.fn(),
    assign: vi.fn(),
    setStatus: vi.fn(),
    addMessage: vi.fn(),
  },
  downloadAttachment: vi.fn(),
}));

const { api } = await import("../lib/api");
const { default: AdminTicket } = await import("./AdminTicket");

beforeEach(() => {
  vi.clearAllMocks();
  currentUser = { isAdmin: true, isStaff: true };
  api.categories.mockResolvedValue(CATEGORIES);
  api.teams.mockResolvedValue(TEAMS);
  api.agents.mockResolvedValue(AGENTS);
});

/** Resolve after a real tick, so reference data lands *after* the first
 *  render — matching production, where these are network calls. Resolving
 *  instantly hides ordering bugs in uncontrolled form inputs. */
const slow = (value) => new Promise((resolve) => setTimeout(() => resolve(value), 25));

async function renderTicket(overrides = {}) {
  api.ticket.mockResolvedValue(makeTicket(overrides));
  const result = renderAtTicket(<AdminTicket />, {
    path: "/admin/tickets/:id",
    at: "/admin/tickets/4",
  });
  await waitFor(() => expect(api.categories).toHaveBeenCalled());
  return result;
}

const categorySelect = () => screen.getByLabelText(/^category$/i);
const prioritySelect = () => screen.getByLabelText(/^priority$/i);
const teamSelect = () => screen.getByLabelText(/^team$/i);

describe("triage form", () => {
  it("pre-selects the category the customer chose, even when the options arrive late", async () => {
    // Regression: reference data arrives *after* the form's first render.
    // With an uncontrolled defaultValue the select fell back to the first
    // option alphabetically ("Account"), so triaging silently recategorised
    // the ticket. The late resolve here is what makes this test bite — with
    // instantly-resolved mocks the bug does not reproduce.
    api.categories.mockReturnValue(slow(CATEGORIES));
    api.teams.mockReturnValue(slow(TEAMS));
    api.agents.mockReturnValue(slow(AGENTS));

    await renderTicket({ category: { id: 3, name: "Delivery / shipping" } });

    // Wait for the options to actually be in the DOM before asserting.
    await waitFor(() =>
      expect(
        within(categorySelect()).getByRole("option", { name: "Delivery / shipping" })
      ).toBeInTheDocument()
    );

    expect(categorySelect()).toHaveValue("3");
    expect(
      within(categorySelect()).getByRole("option", { selected: true })
    ).toHaveTextContent("Delivery / shipping");
  });

  it("submits the customer's category when reference data arrived late", async () => {
    const user = userEvent.setup();
    api.categories.mockReturnValue(slow(CATEGORIES));
    api.teams.mockReturnValue(slow(TEAMS));
    api.agents.mockReturnValue(slow(AGENTS));
    api.triage.mockResolvedValue(makeTicket({ status: "ASSIGNED" }));

    await renderTicket({ category: { id: 3, name: "Delivery / shipping" } });
    await waitFor(() =>
      expect(
        within(teamSelect()).getByRole("option", { name: "Logistics" })
      ).toBeInTheDocument()
    );

    await user.selectOptions(teamSelect(), "3");
    await user.click(screen.getByRole("button", { name: /triage and route/i }));

    await waitFor(() => expect(api.triage).toHaveBeenCalled());
    // Not 5 ("Account", the first option) — the customer's actual choice.
    expect(api.triage.mock.calls[0][1].category_id).toBe(3);
  });

  it("submits the category, priority and team the admin picked", async () => {
    const user = userEvent.setup();
    api.triage.mockResolvedValue(makeTicket({ status: "ASSIGNED" }));
    await renderTicket();
    await waitFor(() => expect(categorySelect()).toHaveValue("3"));

    await user.selectOptions(prioritySelect(), "high");
    await user.selectOptions(teamSelect(), "3");
    await user.click(screen.getByRole("button", { name: /triage and route/i }));

    await waitFor(() => expect(api.triage).toHaveBeenCalledTimes(1));
    expect(api.triage).toHaveBeenCalledWith(4, {
      category_id: 3,
      priority: "high",
      team_id: 3,
    });
  });

  it("keeps the customer's category when the admin only sets priority and team", async () => {
    const user = userEvent.setup();
    api.triage.mockResolvedValue(makeTicket({ status: "ASSIGNED" }));
    await renderTicket({ category: { id: 5, name: "Account" } });
    await waitFor(() => expect(categorySelect()).toHaveValue("5"));

    await user.selectOptions(teamSelect(), "1");
    await user.click(screen.getByRole("button", { name: /triage and route/i }));

    await waitFor(() => expect(api.triage).toHaveBeenCalled());
    expect(api.triage.mock.calls[0][1].category_id).toBe(5);
  });

  it("lets the admin correct a miscategorised ticket", async () => {
    const user = userEvent.setup();
    api.triage.mockResolvedValue(makeTicket({ status: "ASSIGNED" }));
    await renderTicket({ category: { id: 5, name: "Account" } });
    await waitFor(() => expect(categorySelect()).toHaveValue("5"));

    await user.selectOptions(categorySelect(), "1");
    await user.selectOptions(teamSelect(), "1");
    await user.click(screen.getByRole("button", { name: /triage and route/i }));

    await waitFor(() => expect(api.triage).toHaveBeenCalled());
    expect(api.triage.mock.calls[0][1].category_id).toBe(1);
  });

  it("will not triage without a team — routing is the point of the step", async () => {
    const user = userEvent.setup();
    await renderTicket();
    await waitFor(() => expect(categorySelect()).toHaveValue("3"));

    await user.selectOptions(prioritySelect(), "urgent");
    await user.click(screen.getByRole("button", { name: /triage and route/i }));

    expect(api.triage).not.toHaveBeenCalled();
  });

  it("is hidden from agents — only admins triage", async () => {
    currentUser = { isAdmin: false, isStaff: true };
    await renderTicket();

    expect(
      screen.queryByRole("button", { name: /triage and route/i })
    ).not.toBeInTheDocument();
    expect(screen.getByText(/hasn’t been triaged yet/i)).toBeInTheDocument();
  });

  it("is gone once the ticket has been triaged", async () => {
    await renderTicket({ status: "ASSIGNED", priority: "high" });

    expect(
      screen.queryByRole("button", { name: /triage and route/i })
    ).not.toBeInTheDocument();
    expect(screen.getByText(/work this ticket/i)).toBeInTheDocument();
  });

  it("surfaces a rejected transition from the server", async () => {
    const user = userEvent.setup();
    api.triage.mockRejectedValue(new Error("cannot move ticket from NEW to TRIAGED"));
    await renderTicket();
    await waitFor(() => expect(categorySelect()).toHaveValue("3"));

    await user.selectOptions(teamSelect(), "3");
    await user.click(screen.getByRole("button", { name: /triage and route/i }));

    expect(
      await screen.findByText(/cannot move ticket from NEW to TRIAGED/i)
    ).toBeInTheDocument();
  });
});

describe("agent workspace", () => {
  it("offers only the next legal status", async () => {
    await renderTicket({ status: "ASSIGNED", priority: "high" });

    expect(
      screen.getByRole("button", { name: /mark in progress/i })
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /mark resolved/i })
    ).not.toBeInTheDocument();
  });

  it("advances to resolve once work is in progress", async () => {
    const user = userEvent.setup();
    api.setStatus.mockResolvedValue(makeTicket({ status: "RESOLVED" }));
    await renderTicket({ status: "IN_PROGRESS", priority: "high" });

    await user.click(screen.getByRole("button", { name: /mark resolved/i }));
    await waitFor(() => expect(api.setStatus).toHaveBeenCalledWith(4, "RESOLVED"));
  });

  it("shows no action once the ball is with the customer", async () => {
    await renderTicket({ status: "RESOLVED", priority: "high" });

    expect(screen.getByText(/waiting on the customer/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^mark /i })).not.toBeInTheDocument();
  });

  it("assigns to the chosen agent", async () => {
    const user = userEvent.setup();
    api.assign.mockResolvedValue(
      makeTicket({ status: "ASSIGNED", assignee: AGENTS[0] })
    );
    await renderTicket({ status: "ASSIGNED", priority: "high" });

    await user.selectOptions(screen.getByLabelText(/assign to/i), "2");
    await waitFor(() => expect(api.assign).toHaveBeenCalledWith(4, 2));
  });

  it("hides the assignee picker from non-admin agents", async () => {
    currentUser = { isAdmin: false, isStaff: true };
    await renderTicket({ status: "ASSIGNED", priority: "high" });

    expect(screen.queryByLabelText(/assign to/i)).not.toBeInTheDocument();
    // But they can still do the work.
    expect(
      screen.getByRole("button", { name: /mark in progress/i })
    ).toBeInTheDocument();
  });
});

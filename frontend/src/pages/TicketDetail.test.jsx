/**
 * Customer status view (RULES.md T11).
 *
 * This is how the resolution gets communicated back to the person who raised
 * the ticket — the last step of the whole process. If it breaks, tickets get
 * resolved and the customer never finds out.
 */

import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CUSTOMER, makeTicket, renderAtTicket } from "../test/helpers";

let currentUser = { user: CUSTOMER };

vi.mock("../context/auth", () => ({ useAuth: () => currentUser }));

vi.mock("../lib/api", () => ({
  api: { ticket: vi.fn(), setStatus: vi.fn(), addMessage: vi.fn() },
  downloadAttachment: vi.fn(),
}));

const { api, downloadAttachment } = await import("../lib/api");
const { default: TicketDetail } = await import("./TicketDetail");

beforeEach(() => {
  vi.clearAllMocks();
  currentUser = { user: CUSTOMER };
});

async function renderTicket(overrides = {}) {
  api.ticket.mockResolvedValue(makeTicket(overrides));
  renderAtTicket(<TicketDetail />);
  await screen.findByRole("heading", { level: 1 });
}

describe("status visibility", () => {
  it("shows the current status and the facts that matter to a customer", async () => {
    await renderTicket({
      status: "ASSIGNED",
      priority: "high",
      team: { id: 3, name: "Logistics" },
    });

    expect(screen.getByText("Assigned")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
    expect(screen.getByText("Logistics")).toBeInTheDocument();
  });

  it("says the ticket is not routed yet before triage", async () => {
    await renderTicket({ status: "NEW" });

    expect(screen.getByText("New")).toBeInTheDocument();
    expect(screen.getByText(/not routed yet/i)).toBeInTheDocument();
    expect(screen.getByText("unset")).toBeInTheDocument();
  });

  it("renders the full status history with who changed it", async () => {
    await renderTicket({
      status: "RESOLVED",
      history: [
        {
          id: 1,
          from_status: "NEW",
          to_status: "TRIAGED",
          changed_at: "2026-08-15T14:45:04Z",
          note: "priority=high",
          actor: { id: 3, name: "Avery Admin", role: "admin", email: "a@example.com" },
        },
        {
          id: 2,
          from_status: "IN_PROGRESS",
          to_status: "RESOLVED",
          changed_at: "2026-08-15T14:45:44Z",
          note: null,
          actor: { id: 2, name: "Alex Agent", role: "agent", email: "b@example.com" },
        },
      ],
    });

    expect(screen.getByText("Triaged")).toBeInTheDocument();
    expect(screen.getByText(/by Avery Admin/)).toBeInTheDocument();
    expect(screen.getByText(/priority=high/)).toBeInTheDocument();
    expect(screen.getByText(/by Alex Agent/)).toBeInTheDocument();
  });

  it("shows the agent's reply in the conversation", async () => {
    await renderTicket({
      status: "RESOLVED",
      messages: [
        ...makeTicket().messages,
        {
          id: 2,
          body: "Replacement shipped today.",
          created_at: "2026-08-15T14:45:36Z",
          sender: { id: 2, name: "Alex Agent", role: "agent", email: "b@example.com" },
          attachments: [
            {
              id: 7,
              filename: "label.pdf",
              content_type: "application/pdf",
              size_bytes: 2048,
            },
          ],
        },
      ],
    });

    expect(screen.getByText("Replacement shipped today.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /label\.pdf/ })).toBeInTheDocument();
  });
});

describe("resolution handoff", () => {
  it("asks the requester to confirm once support marks it resolved", async () => {
    await renderTicket({ status: "RESOLVED" });

    expect(screen.getByText(/support marked this resolved/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /yes, close it/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /no, reopen/i })).toBeInTheDocument();
  });

  it("closes the ticket when the customer confirms", async () => {
    const user = userEvent.setup();
    api.setStatus.mockResolvedValue(makeTicket({ status: "CLOSED" }));
    await renderTicket({ status: "RESOLVED" });

    await user.click(screen.getByRole("button", { name: /yes, close it/i }));

    await waitFor(() => expect(api.setStatus).toHaveBeenCalledWith(4, "CLOSED"));
    expect(await screen.findByText(/this ticket is closed/i)).toBeInTheDocument();
  });

  it("reopens the ticket when the fix did not work", async () => {
    const user = userEvent.setup();
    api.setStatus.mockResolvedValue(makeTicket({ status: "REOPENED" }));
    await renderTicket({ status: "RESOLVED" });

    await user.click(screen.getByRole("button", { name: /no, reopen/i }));

    await waitFor(() =>
      expect(api.setStatus).toHaveBeenCalledWith(4, "REOPENED", "Customer reopened")
    );
  });

  it("lets a customer reopen a closed ticket", async () => {
    const user = userEvent.setup();
    api.setStatus.mockResolvedValue(makeTicket({ status: "REOPENED" }));
    await renderTicket({ status: "CLOSED" });

    await user.click(screen.getByRole("button", { name: /reopen it/i }));
    await waitFor(() =>
      expect(api.setStatus).toHaveBeenCalledWith(4, "REOPENED", "Customer reopened")
    );
  });

  it("does not offer close/reopen to someone who is not the requester", async () => {
    // A staff member viewing the customer-facing page must not close it on
    // the customer's behalf — that decision is the requester's.
    currentUser = { user: { ...CUSTOMER, id: 99, role: "agent" } };
    await renderTicket({ status: "RESOLVED" });

    expect(
      screen.queryByRole("button", { name: /yes, close it/i })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /no, reopen/i })
    ).not.toBeInTheDocument();
  });

  it("offers no close prompt while work is still in progress", async () => {
    await renderTicket({ status: "IN_PROGRESS" });

    expect(screen.queryByText(/support marked this resolved/i)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /yes, close it/i })
    ).not.toBeInTheDocument();
  });

  it("surfaces a rejected status change instead of silently doing nothing", async () => {
    const user = userEvent.setup();
    api.setStatus.mockRejectedValue(
      new Error("cannot move ticket from CLOSED to CLOSED")
    );
    await renderTicket({ status: "RESOLVED" });

    await user.click(screen.getByRole("button", { name: /yes, close it/i }));

    expect(
      await screen.findByText(/cannot move ticket from CLOSED to CLOSED/i)
    ).toBeInTheDocument();
  });
});

describe("replying", () => {
  it("sends a reply and clears the box", async () => {
    const user = userEvent.setup();
    api.addMessage.mockResolvedValue(makeTicket());
    await renderTicket({ status: "IN_PROGRESS" });

    const box = screen.getByPlaceholderText(/write a message/i);
    await user.type(box, "Any update on this?");
    await user.click(screen.getByRole("button", { name: /send reply/i }));

    await waitFor(() => expect(api.addMessage).toHaveBeenCalledTimes(1));
    const [ticketId, form] = api.addMessage.mock.calls[0];
    expect(ticketId).toBe(4);
    expect(form.get("body")).toBe("Any update on this?");
    await waitFor(() => expect(box).toHaveValue(""));
  });

  it("downloads an attachment through the API, not a public URL", async () => {
    const user = userEvent.setup();
    const attachment = {
      id: 7,
      filename: "receipt.png",
      content_type: "image/png",
      size_bytes: 1024,
    };
    await renderTicket({
      messages: [{ ...makeTicket().messages[0], attachments: [attachment] }],
    });

    await user.click(screen.getByRole("button", { name: /receipt\.png/ }));
    expect(downloadAttachment).toHaveBeenCalledWith(4, attachment);
  });
});

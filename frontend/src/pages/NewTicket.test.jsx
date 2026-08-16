/**
 * Ticket-creation form (RULES.md T11).
 *
 * The screen where a customer first reaches support — a silent break here
 * means tickets never get raised at all.
 */

import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATEGORIES, renderAtTicket } from "../test/helpers";

const navigate = vi.fn();

vi.mock("react-router-dom", async () => ({
  ...(await vi.importActual("react-router-dom")),
  useNavigate: () => navigate,
}));

vi.mock("../lib/api", () => ({
  api: { categories: vi.fn(), createTicket: vi.fn() },
  downloadAttachment: vi.fn(),
}));

const { api } = await import("../lib/api");
const { default: NewTicket } = await import("./NewTicket");

beforeEach(() => {
  vi.clearAllMocks();
  api.categories.mockResolvedValue(CATEGORIES);
  api.createTicket.mockResolvedValue({ id: 42 });
});

function renderForm() {
  return renderAtTicket(<NewTicket />, { path: "/tickets/new", at: "/tickets/new" });
}

describe("NewTicket", () => {
  it("lists the categories a customer can choose from", async () => {
    renderForm();
    await waitFor(() => expect(api.categories).toHaveBeenCalled());

    const select = screen.getByRole("combobox");
    for (const category of CATEGORIES) {
      expect(screen.getByRole("option", { name: category.name })).toBeInTheDocument();
    }
    // Nothing preselected — the customer must make a choice.
    expect(select).toHaveValue("");
  });

  it("submits subject, body and category as multipart form data", async () => {
    const user = userEvent.setup();
    renderForm();
    await waitFor(() => expect(api.categories).toHaveBeenCalled());

    await user.selectOptions(screen.getByRole("combobox"), "3");
    await user.type(screen.getByLabelText(/subject/i), "Package never arrived");
    await user.type(
      screen.getByLabelText(/describe the problem/i),
      "Tracking says delivered."
    );
    await user.click(screen.getByRole("button", { name: /submit ticket/i }));

    await waitFor(() => expect(api.createTicket).toHaveBeenCalledTimes(1));

    const form = api.createTicket.mock.calls[0][0];
    expect(form).toBeInstanceOf(FormData);
    expect(form.get("subject")).toBe("Package never arrived");
    expect(form.get("body")).toBe("Tracking says delivered.");
    expect(form.get("category_id")).toBe("3");
  });

  it("includes an attached file in the submission", async () => {
    const user = userEvent.setup();
    renderForm();
    await waitFor(() => expect(api.categories).toHaveBeenCalled());

    const file = new File(["fake-image"], "receipt.png", { type: "image/png" });
    await user.selectOptions(screen.getByRole("combobox"), "3");
    await user.type(screen.getByLabelText(/subject/i), "s");
    await user.type(screen.getByLabelText(/describe the problem/i), "b");
    await user.upload(screen.getByLabelText(/attach a screenshot/i), file);
    await user.click(screen.getByRole("button", { name: /submit ticket/i }));

    await waitFor(() => expect(api.createTicket).toHaveBeenCalled());
    expect(api.createTicket.mock.calls[0][0].get("files")).toEqual(file);
  });

  it("goes to the new ticket after a successful submission", async () => {
    const user = userEvent.setup();
    renderForm();
    await waitFor(() => expect(api.categories).toHaveBeenCalled());

    await user.selectOptions(screen.getByRole("combobox"), "3");
    await user.type(screen.getByLabelText(/subject/i), "s");
    await user.type(screen.getByLabelText(/describe the problem/i), "b");
    await user.click(screen.getByRole("button", { name: /submit ticket/i }));

    await waitFor(() => expect(navigate).toHaveBeenCalledWith("/tickets/42"));
  });

  it("shows the server's error and stays on the form when submission fails", async () => {
    const user = userEvent.setup();
    api.createTicket.mockRejectedValue(new Error("File type not allowed"));
    renderForm();
    await waitFor(() => expect(api.categories).toHaveBeenCalled());

    await user.selectOptions(screen.getByRole("combobox"), "3");
    await user.type(screen.getByLabelText(/subject/i), "s");
    await user.type(screen.getByLabelText(/describe the problem/i), "b");
    await user.click(screen.getByRole("button", { name: /submit ticket/i }));

    expect(await screen.findByText("File type not allowed")).toBeInTheDocument();
    expect(navigate).not.toHaveBeenCalled();
    // The form is still usable — the customer's typing isn't thrown away.
    expect(screen.getByLabelText(/subject/i)).toHaveValue("s");
  });

  it("does not submit without a category", async () => {
    const user = userEvent.setup();
    renderForm();
    await waitFor(() => expect(api.categories).toHaveBeenCalled());

    await user.type(screen.getByLabelText(/subject/i), "s");
    await user.type(screen.getByLabelText(/describe the problem/i), "b");
    await user.click(screen.getByRole("button", { name: /submit ticket/i }));

    expect(api.createTicket).not.toHaveBeenCalled();
  });
});

import { render } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";

export const CATEGORIES = [
  { id: 5, name: "Account" },
  { id: 3, name: "Delivery / shipping" },
  { id: 1, name: "Order issue" },
];

export const TEAMS = [
  { id: 3, name: "Logistics" },
  { id: 1, name: "Orders" },
];

export const AGENTS = [
  { id: 2, name: "Alex Agent", role: "agent", email: "agent@example.com" },
  { id: 3, name: "Avery Admin", role: "admin", email: "admin@example.com" },
];

export const CUSTOMER = {
  id: 1,
  name: "Casey Customer",
  email: "customer@example.com",
  role: "customer",
};

/** A ticket in whatever state a test needs. Defaults to freshly raised. */
export function makeTicket(overrides = {}) {
  return {
    id: 4,
    subject: "Package marked delivered but never received",
    status: "NEW",
    priority: null,
    created_at: "2026-08-15T14:43:32Z",
    updated_at: "2026-08-15T14:43:32Z",
    category: { id: 3, name: "Delivery / shipping" },
    team: null,
    assignee: null,
    requester: CUSTOMER,
    messages: [
      {
        id: 1,
        body: "Tracking says delivered but nothing arrived.",
        created_at: "2026-08-15T14:43:32Z",
        sender: CUSTOMER,
        attachments: [],
      },
    ],
    history: [],
    ...overrides,
  };
}

/** Render a component that reads :id from the route. */
export function renderAtTicket(ui, { path = "/tickets/:id", at = "/tickets/4" } = {}) {
  return render(
    <MemoryRouter initialEntries={[at]}>
      <Routes>
        <Route path={path} element={ui} />
      </Routes>
    </MemoryRouter>
  );
}

export function renderWithRouter(ui) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

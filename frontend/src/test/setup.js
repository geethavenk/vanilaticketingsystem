import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Each test starts from a clean DOM — no state leaks between tests (RULES.md T4).
afterEach(cleanup);

import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import Login from "./Login";

test("shows the server error when login fails", async () => {
  vi.stubGlobal("fetch", async () => Response.json({ detail: "No active account" }, { status: 401 }));
  render(<Login onSuccess={vi.fn()} />);
  fireEvent.change(screen.getByLabelText("Username"), { target: { value: "x" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "y" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect((await screen.findByRole("alert")).textContent).toBe("No active account");
});

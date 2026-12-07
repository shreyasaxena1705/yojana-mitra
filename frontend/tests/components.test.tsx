import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AuthProvider, LanguageProvider } from "@/app/providers";
import { Button, Input, StatusBadge } from "@/components/ui";
import { RegisterPage } from "@/features/auth/pages";
import { EligibilityLedger } from "@/features/schemes/components";
import type { Assessment } from "@/types/api";

describe("StatusBadge", () => {
  it("uses the spec's citizen-facing labels (§13.3)", () => {
    render(<StatusBadge status="NOT_ELIGIBLE" />);
    expect(screen.getByText("Does not currently match")).toBeInTheDocument();
  });
  it("never shows unknown as not eligible", () => {
    render(<StatusBadge status="MORE_INFORMATION_REQUIRED" />);
    expect(screen.getByText("More information needed")).toBeInTheDocument();
  });
});

describe("Button", () => {
  it("blocks clicks while loading", async () => {
    const onClick = vi.fn();
    render(<Button loading onClick={onClick}>Save</Button>);
    await userEvent.click(screen.getByRole("button"));
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("Input", () => {
  it("links the error message for screen readers", () => {
    render(<Input label="Email" error="Please enter a valid email address." />);
    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input.getAttribute("aria-describedby")).toBeTruthy();
  });
});

const assessment: Assessment = {
  id: "a1", scheme_id: "s1", status: "MORE_INFORMATION_REQUIRED", summary: "We need more information.",
  profile_version: 2, rule_version: 1, assessed_at: "2026-12-07T07:30:00Z", created_at: "2026-12-07T07:30:00Z",
  missing_fields: ["annual_family_income_band"], source_refs: [],
  conditions: [
    { id: "state", field: "state_code", requirement: "State must be Madhya Pradesh", outcome: "PASS", mandatory: true, message: "", source_ref: null },
    { id: "income", field: "annual_family_income", requirement: "Income at most ₹2,50,000", outcome: "UNKNOWN", mandatory: true, message: "Your annual family income was not provided.", source_ref: "p2" },
  ],
};

describe("EligibilityLedger", () => {
  it("shows each condition with its outcome and the missing fields", () => {
    render(<MemoryRouter><EligibilityLedger a={assessment} /></MemoryRouter>);
    expect(screen.getByRole("img", { name: "Matches" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Needs information" })).toBeInTheDocument();
    expect(screen.getByText(/annual family income$/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Update profile" })).toHaveAttribute("href", "/profile");
  });
});

describe("RegisterPage language toggle", () => {
  it("lets the user pick Hindi or English when creating an account", async () => {
    render(<MemoryRouter><LanguageProvider><AuthProvider><RegisterPage /></AuthProvider></LanguageProvider></MemoryRouter>);
    await userEvent.click(screen.getByRole("button", { name: "हिन्दी" }));
    expect(screen.getByRole("heading", { name: "अपना खाता बनाएँ" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByRole("heading", { name: "Create your account" })).toBeInTheDocument();
  });
});

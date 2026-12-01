import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import HomePage from "@/app/page";

describe("landing page", () => {
  it("offers both primary product paths without a login wall", () => {
    render(<HomePage />);
    expect(screen.getByRole("link", { name: /start matching/i })).toHaveAttribute("href", "/tutors");
    expect(screen.getByRole("link", { name: /browse papers/i })).toHaveAttribute("href", "/resources");
    expect(screen.getByText(/built on stripe connect/i)).toBeVisible();
  });
});

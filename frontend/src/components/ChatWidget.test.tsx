import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ChatWidget } from "./ChatWidget";
import { api } from "../lib/api";
import type { ChatContext } from "../lib/types";

vi.mock("../lib/api", () => ({
  api: {
    chat: vi.fn(),
  },
}));

const chatMock = vi.mocked(api.chat);

const context: ChatContext = {
  draft: "Fine. Do whatever you want.",
  relationship_type: "manager",
  safety_flagged: false,
  risk_level: "high",
  risk_rationale: "Several readings are plausible.",
  ambiguity_summary: null,
  interpretations: ["Frustration or disengagement (high likelihood)"],
  confirmed_intent: null,
};

beforeEach(() => {
  vi.clearAllMocks();
  chatMock.mockResolvedValue({
    request_id: "req_test",
    reply: "The risk gate is high because several readings are plausible.",
    language: "en",
    language_name: "English",
    suggestions: ["Explain the readings"],
    grounded: true,
    provider: "heuristic",
    disclaimer: "Explanations, not predictions.",
  });
});

describe("Mirror chat widget", () => {
  it("opens, sends the workspace context, and shows the reply", async () => {
    const user = userEvent.setup();
    render(<ChatWidget context={context} provider="heuristic" />);

    await user.click(screen.getByRole("button", { name: /ask mirror/i }));
    expect(
      screen.getByRole("dialog", { name: /mirror assistant/i }),
    ).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/message mirror/i),
      "Why is this high risk?",
    );
    await user.click(screen.getByRole("button", { name: /send message/i }));

    expect(
      await screen.findByText(
        "The risk gate is high because several readings are plausible.",
      ),
    ).toBeInTheDocument();
    expect(chatMock).toHaveBeenCalledTimes(1);
    expect(chatMock.mock.calls[0][0]).toMatchObject({
      language: null,
      context,
      messages: [{ role: "user", content: "Why is this high risk?" }],
    });
    expect(screen.getByText("Explain the readings")).toBeInTheDocument();
  });

  it("sends the explicitly selected reply language", async () => {
    const user = userEvent.setup();
    render(<ChatWidget context={context} provider="heuristic" />);

    await user.click(screen.getByRole("button", { name: /ask mirror/i }));
    await user.selectOptions(screen.getByLabelText(/reply language/i), "hi");
    await user.type(screen.getByLabelText(/message mirror/i), "जोखिम क्या है?");
    await user.click(screen.getByRole("button", { name: /send message/i }));

    await waitFor(() => expect(chatMock).toHaveBeenCalledTimes(1));
    expect(chatMock.mock.calls[0][0].language).toBe("hi");
  });

  it("closes with Escape and returns focus to the launcher", async () => {
    const user = userEvent.setup();
    render(<ChatWidget context={context} provider="heuristic" />);

    await user.click(screen.getByRole("button", { name: /ask mirror/i }));
    await user.keyboard("{Escape}");

    expect(
      screen.queryByRole("dialog", { name: /mirror assistant/i }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /ask mirror/i })).toHaveFocus();
  });
});

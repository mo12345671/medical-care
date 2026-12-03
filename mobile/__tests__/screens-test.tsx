/**
 * Screen tests against the built-in mock backend (no server needed).
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import type { ReactElement } from "react";

import { setApi } from "../src/api";
import { createMockApi } from "../src/api/mock";
import i18n from "../src/i18n";
import { useApp } from "../src/store/app";

jest.mock("expo-router", () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn(), back: jest.fn() }),
  useSegments: () => [],
}));

import Alerts from "../src/app/(tabs)/alerts";
import Home from "../src/app/(tabs)/index";
import Insights from "../src/app/(tabs)/insights";
import Live from "../src/app/(tabs)/live";
import Disclaimer from "../src/app/disclaimer";
import Login from "../src/app/login";
import Settings from "../src/app/settings";

let api: ReturnType<typeof createMockApi>;

// @testing-library/react-native 14: render and fireEvent are async
async function wrap(ui: ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return await render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>);
}

beforeEach(async () => {
  api = createMockApi({ autoTick: false });
  setApi(api);
  useApp.setState({ ready: true, token: "mock-token", disclaimerAccepted: true, language: "en", babyId: null });
  await i18n.changeLanguage("en");
});

test("home shows the baby, values, severity and the unreviewed-thresholds banner", async () => {
  await wrap(<Home />);
  expect(await screen.findByText("Lina")).toBeTruthy();
  expect(screen.getByText("Skin temp")).toBeTruthy();
  expect(screen.getByTestId("severity-normal")).toBeTruthy();
  expect(await screen.findByText("Thresholds not clinically reviewed")).toBeTruthy();
});

test("home shows a sensor-problem banner when the selected baby's sensor fails", async () => {
  useApp.setState({ babyId: 3 });       // mock baby 3 has periodic sensor dropouts
  for (let i = 0; i < 25; i++) api.tick();
  await wrap(<Home />);
  expect(await screen.findByText("Sara")).toBeTruthy();
  await waitFor(() => expect(screen.getByTestId("banner-sensor")).toBeTruthy());
});

test("fever baby escalates to critical with an emergency line in alerts", async () => {
  useApp.setState({ babyId: 2 });
  for (let i = 0; i < 60; i++) api.tick();
  await wrap(<Alerts />);
  expect(await screen.findByText("High skin temperature")).toBeTruthy();
  expect(screen.getByTestId("severity-critical")).toBeTruthy();
  expect(screen.getAllByText(/contact emergency services or your doctor now/).length).toBeGreaterThan(0);
});

test("acknowledging an alert updates its state", async () => {
  useApp.setState({ babyId: 2 });
  for (let i = 0; i < 60; i++) api.tick();
  await wrap(<Alerts />);
  const ack = await screen.findByTestId(/^ack-/);
  await act(async () => { await fireEvent.press(ack); });
  const id = Number(ack.props.testID?.split("-")[1] ?? 0);
  expect((await api.alerts(2)).find((a) => a.id === id)?.state).toBe("acknowledged");
});

test("live screen draws both charts", async () => {
  await wrap(<Live />);
  expect(await screen.findByTestId("chart-temp")).toBeTruthy();
  expect(screen.getByTestId("chart-hr")).toBeTruthy();
  expect(screen.getByText("Temperature is measured on the skin, not the core.")).toBeTruthy();
});

test("insights show explanation and the skin-temperature note", async () => {
  useApp.setState({ babyId: 2 });
  for (let i = 0; i < 60; i++) api.tick();
  await wrap(<Insights />);
  expect(await screen.findByTestId("explanation")).toBeTruthy();
  expect(screen.getAllByText(/skin/).length).toBeGreaterThan(0);
});

test("arabic translation renders", async () => {
  await i18n.changeLanguage("ar");
  await wrap(<Home />);
  expect(await screen.findByText("حرارة الجلد")).toBeTruthy();
});

test("disclaimer can be accepted", async () => {
  useApp.setState({ disclaimerAccepted: false });
  await wrap(<Disclaimer />);
  expect(screen.getByText(/does not replace medical care/)).toBeTruthy();
  await act(async () => { await fireEvent.press(screen.getByTestId("accept-disclaimer")); });
  expect(useApp.getState().disclaimerAccepted).toBe(true);
});

test("login stores the token", async () => {
  useApp.setState({ token: null });
  await wrap(<Login />);
  await fireEvent.changeText(screen.getByTestId("email"), "parent@example.com");
  await fireEvent.changeText(screen.getByTestId("password"), "secret-pass");
  await act(async () => { await fireEvent.press(screen.getByTestId("submit")); });
  expect(useApp.getState().token).toBe("mock-token");
});

test("settings shows system status", async () => {
  await wrap(<Settings />);
  expect(await screen.findByTestId("system-status")).toBeTruthy();
  expect(await screen.findByText("Thresholds not clinically reviewed")).toBeTruthy();
});

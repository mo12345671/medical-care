import { useApp } from "../store/app";
import { createHttpApi } from "./http";
import { createMockApi } from "./mock";
import type { Api } from "./types";

let injected: Api | null = null;
let mock: Api | null = null;
let http: Api | null = null;

/** Demo (mock) or real server, chosen at runtime on the sign-in screen. */
export function getApi(): Api {
  if (injected) return injected;
  if (useApp.getState().demo) return (mock ??= createMockApi());
  return (http ??= createHttpApi(
    () => useApp.getState().serverUrl,
    () => useApp.getState().token,
    () => void useApp.getState().setToken(null),
  ));
}

/** Tests inject the mock here. */
export function setApi(api: Api): void {
  injected = api;
}

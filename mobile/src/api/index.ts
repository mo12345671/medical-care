import { MOCK } from "../config";
import { useApp } from "../store/app";
import { createHttpApi } from "./http";
import { createMockApi } from "./mock";
import type { Api } from "./types";

let instance: Api | null = null;

export function getApi(): Api {
  if (!instance) {
    instance = MOCK
      ? createMockApi()
      : createHttpApi(() => useApp.getState().token, () => void useApp.getState().setToken(null));
  }
  return instance;
}

/** Tests inject the mock here. */
export function setApi(api: Api): void {
  instance = api;
}

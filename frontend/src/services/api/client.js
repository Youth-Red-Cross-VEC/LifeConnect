// Shared client instance for every API module.
// Production defaults to the same-origin /api proxy. Local development can reach FastAPI directly.
import { createHttpClient } from "../http.js";
import { session } from "../session.js";

const BASE_URL = import.meta.env?.VITE_API_URL ?? (import.meta.env?.PROD ? "" : "http://localhost:8000");

const http = createHttpClient({ baseUrl: BASE_URL, session });

export const request = http.request;
export const logoutPending = session.logoutPending;
export const logout = http.logout;
export const restoreSession = http.restoreSession;

// Session helpers (re-exported so pages keep importing them from "services/api")
export const getToken = session.getToken;
export const setToken = session.setToken;
export const isLoggedIn = session.isLoggedIn;
export const getUserType = session.getUserType;
export const setUserType = session.setUserType;
export const getUserId = session.getUserId;
export const setUserId = session.setUserId;
export const getUsername = session.getUsername;
export const setUsername = session.setUsername;
export const clearSession = session.clear;
export const isAdminLoggedIn = session.isAdminLoggedIn;
export const isDonorLoggedIn = session.isDonorLoggedIn;

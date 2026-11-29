export function loginDestination(from, role) {
  const { pathname, search, hash } = from ?? {};
  const dashboard = `/${role}/dashboard`;
  if (typeof pathname !== "string") return dashboard;

  const isRolePath = pathname.startsWith(`/${role}/`) || (role === "admin" && pathname === "/help");
  if (!isRolePath || /[\\?#]|\/\//.test(pathname)
    || new URL(pathname, "https://example.invalid").pathname !== pathname) return dashboard;

  return {
    pathname,
    search: typeof search === "string" && search.startsWith("?") && !search.includes("#") ? search : "",
    hash: typeof hash === "string" && hash.startsWith("#") ? hash : "",
  };
}

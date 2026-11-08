/** UI affordances only. The server enforces localhost-only administration. */
export const localControls = ['localhost', '127.0.0.1', '::1', '[::1]'].includes(window.location.hostname);

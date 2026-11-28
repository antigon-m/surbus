export async function get(path: string, signal: AbortSignal): Promise<unknown> {
  // Let Strict Mode cancel its first effect before it reaches the network.
  await Promise.resolve();
  signal.throwIfAborted();
  const response = await fetch(`/api/v1${path}`, {
    method: "GET",
    cache: "no-store",
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

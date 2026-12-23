export async function register() {
  if (
    process.env.NEXT_RUNTIME === "nodejs" &&
    process.env.NEXT_PHASE !== "phase-production-build"
  ) {
    const { prices, interval } = await import("./lib/sync");
    const state = globalThis as typeof globalThis & {
      petroTimer?: NodeJS.Timeout;
    };
    if (!state.petroTimer) {
      const tick = () => {
        void prices(true).catch((e) => console.error(e.message));
      };
      tick();
      state.petroTimer = setInterval(tick, interval);
      state.petroTimer.unref();
    }
  }
}

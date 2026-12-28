/** Identifies the assistant as a university prototype on every screen. */
export function PrototypeNotice() {
  return (
    <div className="bg-notice px-4 py-2 text-center text-support font-semibold leading-4 text-white">
      <span>University prototype</span> <span aria-hidden="true">·</span> Not an
      official TD service
    </div>
  );
}

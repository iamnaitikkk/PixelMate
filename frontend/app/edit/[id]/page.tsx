import { EditClient } from "./EditClient";

// Required for `output: "export"` with a dynamic route segment. This app's
// avatar IDs are created at runtime by users (not known at build time), so
// real pages are resolved entirely client-side (see EditClient, which
// fetches the avatar by ID from the Flask API after the page loads in the
// browser): https://nextjs.org/docs/app/guides/static-exports
//
// NOTE: returning an empty array here would be the "no paths known yet"
// signal in newer Next.js versions, but this project pins Next.js 14.2.4,
// whose build step checks `prerenderRoutes.length` rather than whether
// generateStaticParams is exported at all — an empty array is therefore
// indistinguishable from "this function doesn't exist" and fails the
// build. Returning one placeholder id satisfies that check; it's never
// meant to resolve to a real avatar (EditClient handles every id value,
// including ones never seen at build time, since routing past the initial
// HTML shell happens client-side).
export async function generateStaticParams() {
  return [{ id: "placeholder" }];
}

export default function EditPage({ params }: { params: { id: string } }) {
  return <EditClient id={params.id} />;
}

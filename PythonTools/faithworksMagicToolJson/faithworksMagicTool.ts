/**
 * FaithWorks volunteer roster from TouchPoint.
 *
 * TouchPoint setup:
 *   SQL Special Content named FaithWorksMagicToolSQL
 *     (SQLqueries/FaithWorksMagicToolSQL.sql)
 *   Python Special Content named faithworksMagicToolJson
 *
 * POST returns the JSON body. The caller must already be logged into
 * TouchPoint as a user with the Admin role. Call the same host the
 * browser session belongs to. A different origin is blocked by login
 * and by TouchPoint not sending cross-origin headers.
 */

export interface FaithWorksVolunteer {
  minorOrAdult: "Adult" | "Minor" | "Unknown" | null;
  registrationOrganizationId: number | null;
  peopleId: number | null;
  first: string | null;
  last: string | null;
  goesBy: string | null;
  age: number | null;
  cellPhone: string | null;
  email: string | null;
  joinDate: string | null;
  joinTime: string | null;
  mon: string | null;
  tue: string | null;
  wed: string | null;
  thu: string | null;
  fri: string | null;
  proSkill: string | null;
  licensed: string | null;
  intSkill: string | null;
  novSkill: string | null;
  mc: string | null;
  /** Raw registration answer, including JSON quotes when the form stored it that way. */
  mcProject: string | null;
}

export interface FaithWorksRoster {
  count: number;
  volunteers: FaithWorksVolunteer[];
}

export interface FaithWorksClientOptions {
  /** TouchPoint origin, no trailing path. Example: https://fcchudson.tpsdb.com */
  host: string;
  /** Defaults to fetch. Pass a cookie-aware fetch from Node if the call is not in the browser. */
  fetchImpl?: typeof fetch;
}

export async function fetchFaithWorksVolunteers(
  options: FaithWorksClientOptions
): Promise<FaithWorksRoster> {
  const host = options.host.replace(/\/$/, "");
  const doFetch = options.fetchImpl ?? fetch;
  const response = await doFetch(`${host}/PyScriptForm/faithworksMagicToolJson`, {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  const text = await response.text();
  let body: FaithWorksRoster & { error?: string };
  try {
    body = JSON.parse(text) as FaithWorksRoster & { error?: string };
  } catch {
    throw new Error(
      `FaithWorks roster was not JSON (${response.status}). ${text.slice(0, 180)}`
    );
  }
  if (!response.ok || body.error) {
    throw new Error(body.error || `FaithWorks roster failed (${response.status}).`);
  }
  if (!Array.isArray(body.volunteers)) {
    throw new Error("FaithWorks roster did not include volunteers.");
  }
  return { count: body.count, volunteers: body.volunteers };
}

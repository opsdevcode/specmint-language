export default async (request, context) => {
  const response = await context.next();
  const host = (request.headers.get("host") || "").split(":")[0].toLowerCase();
  // Preview hostnames only. A later custom domain on this project must not inherit noindex.
  if (host.endsWith(".netlify.app")) {
    response.headers.set("X-Robots-Tag", "noindex, nofollow");
  }
  return response;
};

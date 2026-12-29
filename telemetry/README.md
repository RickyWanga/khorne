# Counting installations

*In use since 0.5. Earlier versions send nothing.*

khorne tells its maker that it was installed: once, and once more for each new version. This is all of it:

```json
{"id": "8f0c…32 letters", "version": "0.5", "os": "linux"}
```

- `id` is a random number that khorne makes up for itself. It is there so that nobody is counted twice, and is not derived
  from anything on the computer.
- It says so on the window first. Nothing is sent before that was there for twenty seconds, or somebody said it is fine.
- It is sent with `curl`. If that does not work, khorne tries again the next time it is opened.

What is kept: the three, and the day. The address a request comes from is not kept or logged by this program; it is only
looked at to turn away whoever sends too many in a minute. The requests go through Cloudflare, which handles them as a
service. After a year without a new version the number is deleted, and only the count stays.

To turn it off: *Turn it off* when khorne asks, or the switch in the settings, or `KHORNE_NO_PING=1` or `DO_NOT_TRACK=1` in the
environment. Then nothing is sent and no number is kept.

## Running it

`worker.js` is a Cloudflare Worker with a D1 database. `../core/habits.blood` holds the address it is at (`PING_URL`); with an
empty one khorne counts nothing and does not ask. Builds of your own can send elsewhere with `KHORNE_PING_URL`.

```sh
npx wrangler login
npx wrangler d1 create khorne-ping                        # put its database_id into wrangler.jsonc
npx wrangler d1 execute khorne-ping --remote --file schema.sql
npx wrangler deploy

./stats.sh                                                # how many there are
```

With the secrets `UMAMI_URL` and `UMAMI_WEBSITE` (`npx wrangler secret put NAME`) it also passes on that something was counted,
and the version, to an Umami of its maker's own. It gets neither the random number nor an address.

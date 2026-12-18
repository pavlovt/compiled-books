# Day 4: Data: `load`, Invalidation, Streaming and Form Actions

**Goal for today:** choose correctly between universal and server `load`, explain when loads re-run, and build a progressively enhanced form with validation.

This is the day with the most interview questions. Do not skip the quiz.

## Read (45 min)

1. **Kit 4**, “Two kinds of `load`”, “The event object”, “Merging, `data`, and `page.data`”, “`fetch` in load”, “Parallelism, `parent()` and waterfalls”, “Redirects and errors from load”, “Reading data in components”, “Common failure modes”.
2. **Kit 5**, “The dependency model” (first half), “Manual invalidation APIs”, “Streaming” (first half), “Preloading” (first page).
3. **Kit 6**, “6.1 The mental model” to “6.5 SvelteKit 3 behaviour changes”, then “6.8 GET forms” and “6.12 Actions or remote functions?”.

## Core notes (20 min)

### Universal versus server `load`

| | Universal `+page.ts` | Server `+page.server.ts` |
|---|---|---|
| Runs | Server during SSR, then **in the browser** on navigation | **Server only** |
| Can use | Public APIs, anything the browser could do | Database, secrets, `cookies`, `locals`, `request` |
| Return value | Anything (even components, classes) | Must be serialisable by `devalue`: Date, Map, Set and BigInt are fine; functions are not, and class instances only if registered with the `transport` hook |
| On client navigation | Calls the API directly from the browser | The browser fetches `__data.json` from your server |

```ts
// src/routes/blog/[slug]/+page.server.ts
import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { getPost } from '#lib/server/posts.js';

export const load: PageServerLoad = async ({ params }) => {
	const post = await getPost(params.slug);
	if (!post) error(404, 'Post not found');
	return { post: { title: post.title, html: post.html } }; // project, don't leak the row
};
```

- Everything a server `load` returns is **sent to the browser**. Return only what the page needs, never the whole database row.
- If both exist for one route, the server load runs first and its result arrives in the universal load as `event.data`. The universal result **replaces** it, so forward what you need.
- Data merges shallowly from the root layout down to the page. A component gets its own and its ancestors’ data as the `data` prop. Use `page.data` (from `$app/state`) when a parent needs child data, such as the `<title>`.
- Derive from `data` with `$derived`. Copying `data.x` into `$state` freezes the first value, because components are **reused** when you navigate between two URLs of the same route.

### The `fetch` in load

Use the `fetch` passed in the event, not the global one:

- It forwards cookies and `authorization` for same-origin requests.
- It resolves relative URLs on the server.
- Internal requests (`/api/...`) are dispatched in-process, without HTTP.
- During SSR, responses fetched in a **universal** load are inlined into the HTML and replayed during hydration, so the browser does not fetch them again.

```ts
// src/routes/weather/[city]/+page.ts (universal load)
import { error } from '@sveltejs/kit';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params }) => {
	const url = `https://api.example.com/weather?city=${encodeURIComponent(params.city)}`;
	const res = await fetch(url); // the event's fetch, not the global one
	if (!res.ok) error(res.status, 'Weather service unavailable');
	return { weather: await res.json() };
};
```

What happens when someone opens `/weather/sofia` directly:

1. The load runs on the server and calls the weather API.
2. SvelteKit embeds the response in the HTML it sends.
3. When the page hydrates, the load runs again in the browser. Its `fetch(url)` is answered from the embedded copy, so the API is not called a second time.
4. On a later client-side navigation to `/weather/varna`, the load runs only in the browser, and the same line is an ordinary request from the browser to the API. The API must allow that with CORS headers; if it does not, or it needs a secret key, call it from a server load instead.

With the global `fetch`, steps 1 and 4 still work, but step 3 becomes a second, real request: every direct visit calls the API twice, and the page can flash if the two answers differ. `invalidate(url)` would also not re-run this load, because only the event’s `fetch` records the URL as a dependency.

The other two benefits apply to your own origin. A relative URL such as `fetch('/robots.txt')` works during SSR, and the request carries the visitor’s cookies. For your own data, though, do not `fetch` your own `+server.ts` from a load (Day 3): use a server load that imports the function from `#lib/server/` directly.

### Do not fetch your own endpoint

Say the posts live in a database and you also expose them at `/api/posts` for a mobile app. The tempting page load calls that endpoint:

```ts
// src/routes/posts/+page.ts (avoid)
export const load: PageLoad = async ({ fetch }) => {
	const res = await fetch('/api/posts');
	return { posts: await res.json() };
};
```

That works, but every step is a detour. On the server, SvelteKit dispatches the request in-process, so it runs `handle` again, the endpoint turns the rows into JSON, and the load parses the JSON back. On client navigation it is a real HTTP request from the browser. Along the way you lose the types (`res.json()` is `any`), Dates become strings, and you need a second place that checks who may read the data.

Put the logic in one function and call it:

```ts
// src/lib/server/posts.ts
export async function listPosts(userId: string) {
	return db.post.findMany({ where: { authorId: userId } });
}
```

```ts
// src/routes/posts/+page.server.ts
import { listPosts } from '#lib/server/posts.js';

export const load: PageServerLoad = async ({ locals }) => {
	return { posts: await listPosts(locals.user.id) };
};
```

```ts
// src/routes/api/posts/+server.ts, for the mobile app
import { json } from '@sveltejs/kit';
import { listPosts } from '#lib/server/posts.js';

export const GET: RequestHandler = async ({ locals }) => {
	return json(await listPosts(locals.user.id));
};
```

The page gets typed data with one function call, the endpoint stays for other clients, and both share the same code. The `#lib/server/` path also guarantees the database code can never be imported into the browser bundle. Fetching from a load is right for *someone else’s* API, like the weather example above.

### Why `+page.ts` cannot import `#lib/server/`

The same `import { listPosts } from '#lib/server/posts.js'` that works in `+page.server.ts` fails the build in `+page.ts`. The import syntax is the same in both files. What differs is where the code runs.

A universal load also runs in the browser, so everything it imports goes into the client bundle. That would include everything `posts.ts` imports: the database client, connection strings, secrets. Much of it could not run in a browser anyway (`node:fs`, `pg`, `better-sqlite3`).

SvelteKit therefore treats some modules as **server-only**:

- anything inside `src/lib/server/`, however you import it (`$lib/server/`, `#lib/server/` or a relative path), because the check uses the resolved file path;
- any file named `*.server.ts` or `*.server.js`;
- `$env/static/private` and `$env/dynamic/private`;
- `$app/server`.

While it builds, SvelteKit follows the import graph from every file that can reach the browser: universal loads, `.svelte` components and whatever they import. If it reaches a server-only module, the build stops with an error like this:

```
Cannot import $lib/server/posts.js into code that runs in the browser
```

Indirect imports count too. If `+page.ts` imports `utils.ts` and `utils.ts` imports `#lib/server/posts.js`, the build fails the same way.

The example has a second reason it must be a server load: `locals`. The `handle` hook in `hooks.server.ts` fills `locals`, for example with the user from the session cookie. That hook never runs in the browser, so a universal load has no `locals` at all.

The rule of thumb for an interview: **`+page.server.ts` for anything private** (database, secrets, `locals`, cookies); **`+page.ts` for code that is safe to run anywhere** (public APIs through the event’s `fetch`, or returning values that cannot be serialised, such as components).

### Parallelism and waterfalls

- All `load` functions for a route **start in parallel**. `await parent()` makes one wait for its parent: start independent work *before* awaiting `parent()`.
- Consequence for security: a redirect in a layout `load` does **not** stop the page `load` from running. Do authorisation in `handle` or in each load (Day 7).

### Errors and redirects

```ts
import { error, redirect } from '@sveltejs/kit';
error(404, 'Not found');        // throws: renders the nearest +error.svelte
redirect(303, '/login');        // throws: redirect
```

- Both **throw** by themselves (since SvelteKit 2, no `throw` keyword needed). Never wrap them in a catch-all `try/catch`; if you must catch, rethrow when `isHttpError(e)` or `isRedirect(e)`.
- External redirects throw in SvelteKit 3 unless you opt in with `{ external: true }`.

### When does a `load` re-run?

SvelteKit tracks what each `load` **reads**:

- `params.x` that it read changed;
- `url.pathname`, or a search param it read with `url.searchParams.get('q')` (tracked per key), changed;
- it awaited `parent()` and the parent re-ran;
- it called `depends('app:cart')` and someone called `invalidate('app:cart')`, or, in a universal load, it fetched a URL and someone called `invalidate` with that URL;
- someone called `refreshAll()` (SvelteKit 3; `invalidateAll()` is deprecated).

Loads whose inputs did not change are skipped. A re-run updates the component’s `data` prop; it does not recreate the component.

Server loads never register fetched URLs as dependencies (the dependency list is sent to the browser), so use `depends('app:id')` identifiers there.

### `depends`, `invalidate` and `refreshAll` in practice

SvelteKit re-runs loads on its own when params or the URL change. Sometimes the data changes while the URL stays the same: the user adds an item to the cart from a button, and the cart badge in the layout must update. These three functions, all for that case, work as a pair of label and trigger plus a big hammer.

In one sentence: `depends` tags a load with a label, and `invalidate(label)` re-runs every load on the current page that has that tag.

**`depends('app:cart')`** is called inside a `load`. It attaches a label to that load: “I depend on the cart.” It does nothing else and returns nothing. The label is any string of the form `name:something` (`app:cart`, `data:posts:42`); a bare `cart` is not valid, because SvelteKit treats the label as a URL.

```ts
// src/routes/+layout.server.ts
export const load: LayoutServerLoad = async ({ depends, locals }) => {
	depends('app:cart');
	return { cart: await getCart(locals.user?.id) };
};
```

**`invalidate('app:cart')`** is called in the browser, from `$app/navigation`. It says: “the cart has changed.” SvelteKit re-runs every load of the current page that declared that label, and only those. Every other load keeps its data. It returns a promise that resolves once the page shows the new data.

```html
<script lang="ts">
	import { invalidate } from '$app/navigation';

	async function addToCart(id: string) {
		await fetch('/api/cart', { method: 'POST', body: JSON.stringify({ id }) });
		await invalidate('app:cart'); // only the layout load above runs again
	}
</script>
```

For a universal load you can also pass the URL it fetched, `invalidate('https://api.example.com/cart')`, since the event’s `fetch` records URLs as labels. The URL must match exactly, query string included. Server loads have only the labels you give them with `depends`.

**`refreshAll()`**, also from `$app/navigation`, ignores labels and re-runs every load of the current page, plus every remote query (Day 7). Use it for a “refresh” button, or after a change whose effects you cannot list. It is what `use:enhance` calls after a successful action. Clicking a link to the page you are already on does the same. `invalidateAll()` is the SvelteKit 2 name; it is deprecated, and unlike `refreshAll()` it resets `page.state`.

| | Re-runs | Typical use |
|---|---|---|
| `invalidate('app:cart')` | Loads that called `depends('app:cart')` | One known piece of data changed |
| `invalidate(url)` | Universal loads that fetched that exact URL | Data from an external API changed |
| `refreshAll()` | All loads of the page and all remote queries | “Refresh”, or after a form action |

In all three cases the component is not recreated. Its `data` prop is replaced, so anything you derived with `$derived` updates and anything you copied into `$state` does not.

### Streaming

```ts
export const load: PageServerLoad = async () => {
	const comments = getComments().catch(() => []); // a promise, not awaited
	const post = await getPost();                    // essential: awaited
	return { post, comments };
};
```

```html
{#await data.comments}<p>Loading comments…</p>{:then comments}…{/await}
```

- Only **server** loads stream. Return un-awaited promises for secondary data; await what the page cannot render without (and anything SEO-critical).
- Once streaming starts, the status code, headers, cookies and redirects can no longer change.
- Attach a `.catch` to streamed promises so a rejection does not become an unhandled rejection.

### Form actions

```ts
// src/routes/guestbook/+page.server.ts
import { fail } from '@sveltejs/kit';
import type { Actions } from './$types';

export const actions = {
	default: async ({ request }) => {
		const data = await request.formData();
		const name = String(data.get('name') ?? '');
		if (!name.trim()) return fail(400, { name, errors: { name: 'Name is required' } });
		await save(name);
		return { success: true };
	}
} satisfies Actions;
```

```html
<script lang="ts">
	import { enhance } from '$app/forms';
	let { data, form } = $props();
</script>

<form method="POST" use:enhance>
	<input name="name" value={form?.name ?? ''} />
	{#if form?.errors?.name}<p role="alert">{form.errors.name}</p>{/if}
	<button>Sign</button>
</form>
```

- An action is a **POST to the page URL**. Order: the action runs, then the loads re-run, then the page renders with the action’s return value as the `form` prop.
- Named actions: `export const actions = { create: async (event) => {…}, remove: async (event) => {…} }`, posted to with `<form action="?/create">` or `<button formaction="?/remove">`. A route cannot mix `default` with named actions.
- `return fail(status, data)` for validation errors (the form re-renders with `form` set). `redirect()` and `error()` are thrown, as in `load`. `satisfies Actions` keeps `form` typed.
- **It works without JavaScript.** That is progressive enhancement: the browser posts, the server renders the result.
- `use:enhance` makes it work without a full reload. With no argument it: submits with `fetch`, updates `form`, resets the form on success, calls `refreshAll()`, follows redirects and renders errors. Passing a callback lets you show pending state or keep the inputs. Call `update()` to keep the defaults.
- SvelteKit 3: enhanced failures return the real HTTP status (400, 422…), and an enhanced form that posts to **another** page now navigates there (use `update({ navigate: false })` for widget-style posts).
- GET forms (`<form method="GET">`) are navigations, not actions. Use them for search and filters; the query ends up in the URL.
- CSRF: SvelteKit rejects cross-origin form POSTs in production by checking the `Origin` header.

### What `<form method="POST" use:enhance>` does

Take the line apart:

- `<form>` with no `action` attribute posts to the URL of the current page. On a page with a `default` action, that is the action that runs. With named actions you add `action="?/create"`.
- `method="POST"` is required. Actions only answer POST. A form without it is a GET form, which is a navigation (it puts the fields in the query string) and runs no action.
- `use:enhance` applies the `enhance` function from `$app/forms` to the form element when it mounts. `use:` is the old Svelte action syntax (Day 2); SvelteKit still uses it here.

Without `use:enhance`, the form still works. The browser posts the fields, the server runs the action and the loads, and sends back a whole new HTML page. The page reloads: scroll position, focus and any state in your components are lost.

With `use:enhance`, the same submission goes through JavaScript:

1. It stops the browser’s own submit and sends the same fields with `fetch`, so there is no reload.
2. The server runs the action and answers with a small JSON result instead of a page.
3. On success it sets the `form` prop, resets the form fields and calls `refreshAll()`, so the loads run again and lists on the page update.
4. On `fail(...)` it sets `form` and keeps the fields, so the user sees the error and their input.
5. On `redirect(...)` it navigates with `goto`. On `error(...)` it renders the nearest `+error.svelte`.

To change that, pass a function. It runs when the form is submitted, and the function it returns runs when the result arrives:

```html
<script lang="ts">
	import { enhance } from '$app/forms';
	let { form } = $props();
	let saving = $state(false);
</script>

<form
	method="POST"
	use:enhance={() => {
		saving = true; // runs on submit
		return async ({ update }) => {
			await update({ reset: false }); // default handling, but keep the inputs
			saving = false;
		};
	}}
>
	<input name="name" />
	<button disabled={saving}>{saving ? 'Saving…' : 'Sign'}</button>
</form>
```

If your returned function does not call `update()`, none of the default behaviour in steps 3 to 5 happens. The same component works both ways: with JavaScript off the form reloads the page, with it on the form updates in place. That is what progressive enhancement means.

### `fail(400)` versus `error(500)`

Both carry an HTTP status, but they lead to different screens.

`fail(400, { ... })` is **returned** from an action. It means “the input was wrong, let the user fix it.” The page renders again as normal, and the object you passed becomes the `form` prop. Use it for validation: an empty field, a duplicate e-mail, a wrong password. The status is usually 400 (bad request) or 422 (input that could not be processed). `fail` exists only in actions; a `load` has no form to show errors in.

`error(500, 'message')` is **thrown**, from a load or an action. It means “this page cannot be shown.” SvelteKit stops, drops the page and renders the nearest `+error.svelte` with `page.status` and `page.error.message`. Use it when there is nothing for the user to correct: the post does not exist (404), they may not see it (403), a service the page needs is down (503 or 500).

```ts
export const actions = {
	default: async ({ request, locals }) => {
		if (!locals.user) error(401, 'Sign in first'); // nothing to fix in the form
		const name = String((await request.formData()).get('name') ?? '');
		if (!name.trim()) return fail(400, { name, errors: { name: 'Name is required' } }); // fixable
		await save(name);
		return { success: true };
	}
} satisfies Actions;
```

| | `fail(400, data)` | `error(500, message)` |
|---|---|---|
| How | `return` it | Call it; it throws |
| Where | Form actions only | Loads, actions, endpoints, hooks |
| User sees | The same page with the form and the error message | `+error.svelte` instead of the page |
| Data | Your object, as the `form` prop | `{ message }` (shape of `App.Error`), as `page.error` |
| With `use:enhance` | `result.type === 'failure'`; inputs kept | `result.type === 'error'`; error page shown |

You rarely write `error(500)` yourself. A bug that throws an ordinary exception also ends up as a 500, but the user sees only “Internal Error” and the details go to `handleError` (Day 5). Calling `error(...)` is for errors you expect, with a message that is safe to show.

## Hands-on (40 min)

1. Build the guestbook: `src/lib/server/guestbook.ts` with `listEntries`, `validate` and `addEntry`; `src/routes/guestbook/+page.server.ts` with `load` and a default action; `+page.svelte` with `use:enhance`, inline errors and an entries list. The reference solution is Drill 3 in the live-coding playbook.
2. Disable JavaScript in the browser’s dev tools and submit the form. It must still work.
3. Add a `+page.ts` to the blog route from Day 3 that fetches `https://jsonplaceholder.typicode.com/posts/1` with the provided `fetch`. In the Network tab, check that the browser does not request it again on the first page load.
4. Add `depends('app:entries')` to the guestbook load and a button that calls `invalidate('app:entries')`.

## Quiz (15 min)

1. Give three reasons to choose a server `load` and two reasons to choose a universal `load`.
2. Why must you be careful about what a server `load` returns? Show the safe pattern.
3. A page has both `+page.server.ts` and `+page.ts`. What does the component’s `data` prop contain?
4. **Find the bug:**

   ```ts
   let { data } = $props();
   let title = $state(data.post.title);
   ```

   The user navigates from `/blog/a` to `/blog/b` and the title does not change. Why? Fix it.
5. Name four ways a `load` function can be made to re-run.
6. Why should you use the `fetch` passed to `load` instead of the global `fetch`? Give three reasons.
7. Your layout `load` redirects anonymous users to `/login`. Is the page’s server `load` (which reads private data) protected? Explain.
8. **Find the bug:**

   ```ts
   try {
   	const user = await getUser();
   	if (!user) redirect(303, '/login');
   } catch (e) {
   	console.error(e);
   	error(500, 'Failed');
   }
   ```

9. How do you stream a slow, non-essential part of the page? What can no longer change once streaming has started?
10. In what order do the action, the `load` functions and the render happen when a form posts to a page?
11. What is the difference between `return fail(400, {...})` and `error(400, ...)` in an action?
12. What does `use:enhance` do with no arguments? Name four behaviours.
13. Multiple choice: which is true in SvelteKit 3?

    a. `invalidateAll()` is the recommended way to refresh all data
    b. Enhanced failures always return HTTP 200
    c. An enhanced form posting to another page now navigates to it
    d. `fail` must be thrown

14. When should a form use `method="GET"` instead of an action?
15. What is progressive enhancement, and how would you prove in a test that a form has it?

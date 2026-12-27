# Post components

Reference for post authors. The posts themselves follow README, "Adding a blog post".

Shared building blocks for the visual and interactive parts of a post. Write them
as HTML in the markdown body; the generator passes raw HTML through. Inside an HTML
block, markdown is not parsed unless the element carries `markdown="1"`. Styles are
the POST COMPONENTS section of `assets/styles.css`; the small script that adds bars,
the checklist count and the quick-check answer is at the end of
`tools/blog-post.tmpl.html`. Every component reads correctly with JavaScript off,
no third-party script is involved, and the components save nothing and send nothing
anywhere. (A post with boxes to type in adds `assets/keep-typing.js`, which keeps the
words in the tab.)
The only event is GA4 `post_component_use` (`post_slug`, `component`), fired the
first time a reader uses a checklist or quick-check on a page. Every number in a
component carries its source, the same as the body.

"In short" box, directly under the lead:

```html
<aside class="nl-inshort" markdown="1">
<p class="nl-inshort-h">In short</p>

- The answer in one line.
- The one number that matters, [with its source](https://example.gov/).
- What to do next.
</aside>
```

Figure, for a chart, an inline SVG schematic or a comparison table. Give an SVG a
`viewBox`, a `role="img"` and an `aria-label`; it scales to the column. Wrap a wide
table in `<div class="nl-post-figure-scroll">`.

```html
<figure class="nl-post-figure">
  <p class="nl-post-figure-title">What the title says the figure shows</p>
  <svg viewBox="0 0 600 300" role="img" aria-label="One sentence on what it shows">...</svg>
  <figcaption>One sentence on what it shows. Source: <a href="...">Name</a>, retrieved 2026-11-30.</figcaption>
</figure>
```

Bar chart from a table. The table is the data, so crawlers and answer engines read
it as-is; with JavaScript on, a bar is drawn in the last cell of each body row,
scaled to the largest value. That cell holds one number (`$25,000`, `40%`, `3`), not
a range.

```html
<figure class="nl-post-figure">
  <table class="nl-barchart">
    <thead><tr><th>Program</th><th>Cap</th></tr></thead>
    <tbody>
      <tr><td>Program A</td><td>$50,000</td></tr>
      <tr><td>Program B</td><td>$30,000</td></tr>
    </tbody>
  </table>
  <figcaption>Caption with the source.</figcaption>
</figure>
```

Checklist the reader can tick. The count line is optional; its `data-for` names the
list's `id`.

```html
<ul class="nl-checklist" id="before-install">
  <li><label><input type="checkbox"> <span>First thing to check</span></label></li>
  <li><label><input type="checkbox"> <span>Second thing to check</span></label></li>
</ul>
<p class="nl-checklist-count" data-for="before-install" aria-live="polite"></p>
```

Quick-check: a few questions with radio answers, then the result that fits. Once
every question is answered, the script shows each `nl-qc-result` whose `data-when`
conditions all match (`name=value`, space-separated; `*` matches any answer), or
the `nl-qc-none` block when none does. With JavaScript off every result shows, so
each one states its own condition in its text. The form has no `action` and sends
nothing.

```html
<form class="nl-quickcheck">
  <fieldset>
    <legend>1. Does your parent own the home?</legend>
    <label><input type="radio" name="own" value="yes"> Yes</label>
    <label><input type="radio" name="own" value="no"> No</label>
  </fieldset>
  <fieldset>
    <legend>2. Is your parent 60 or older?</legend>
    <label><input type="radio" name="age" value="yes"> Yes</label>
    <label><input type="radio" name="age" value="no"> No</label>
  </fieldset>
  <p class="nl-qc-nojs-note">Each answer below says which answers it fits.</p>
  <div aria-live="polite">
    <div class="nl-qc-result" data-when="own=yes age=yes">If yes to both: ...</div>
    <div class="nl-qc-result" data-when="own=no age=*">If your parent rents: ...</div>
    <div class="nl-qc-none">None of the programs above fits these answers. ...</div>
  </div>
</form>
```

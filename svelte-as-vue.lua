-- pandoc has no Svelte highlighter, so ```svelte blocks would come out
-- uncoloured. Its Vue highlighter fits a Svelte component: markup as HTML and
-- <script lang="ts"> as TypeScript. Svelte's {#if} blocks stay plain.
function CodeBlock(el)
  for i, c in ipairs(el.classes) do
    if c == "svelte" then el.classes[i] = "vue" end
  end
  return el
end

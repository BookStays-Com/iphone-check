// The words that stick out past the side of the screen. The page's own width doesn't tell: main cuts off what spills, so a guest loses the words and the width looks right.
// Lists that slide sideways on purpose don't count, and neither do words only a screen reader gets.
() => {
  const wide = document.documentElement.clientWidth, out = [], walk = document.createTreeWalker(document.querySelector('main') ?? document.body, NodeFilter.SHOW_TEXT), r = document.createRange()
  const slides = e => { for (; e && e.tagName !== 'MAIN'; e = e.parentElement) if (getComputedStyle(e).overflowX !== 'visible') return true; return false }
  while (walk.nextNode()) {
    const n = walk.currentNode; if (!n.data.trim() || /^(SCRIPT|STYLE)$/.test(n.parentElement.tagName)) continue
    r.selectNodeContents(n); const b = r.getBoundingClientRect()
    if (b.width > 1 && (b.right > wide + 1 || b.left < -1) && !slides(n.parentElement)) out.push(n.data.trim().slice(0, 40))
  }
  return out.slice(0, 3)
}

const text = document.querySelector('textarea')
const statusLine = document.querySelector('[role=status]')
document.querySelector('#read').onclick = async () => {
  try {
    const [tab] = await chrome.tabs.query({active:true,currentWindow:true})
    const [selection] = await chrome.scripting.executeScript({
      target:{tabId:tab.id},
      func:()=>window.getSelection().toString().trim().slice(0,3500)
    })
    text.value=selection.result
    statusLine.textContent=text.value?'Review the text before copying.':'Highlight an offer first.'
  } catch { statusLine.textContent='Selection unavailable on this page.' }
}
document.querySelector('#copy').onclick = async () => {
  await navigator.clipboard.writeText(text.value)
  statusLine.textContent='Copied'
}

const assert=require('node:assert/strict')

// Check the displayed ink too. A series or theme rule can override the correct direction.
module.exports=async function expectDirection(locator,expected){
  const {color,text,visible}=await locator.evaluate(node=>({
    color:getComputedStyle(node).color,text:node.textContent,visible:node.getClientRects().length>0,
  }))
  const [r,g,b]=color.match(/\d+/g).map(Number)
  const actual=r>g+35&&r>b+35?'down':g>r+35&&g>b?'up':'unchanged'
  assert.ok(visible,text+' hidden')
  assert.equal(actual,expected,text+' rendered in '+color)
}

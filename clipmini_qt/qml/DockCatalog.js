.pragma library
// Stable preference keys; the original ten options are deliberately unchanged.
var groups = [
    {label:"经典",items:[
        {key:"cloud",label:"微笑云"},{key:"star",label:"眨眼星"},
        {key:"ghost",label:"小幽灵"},{key:"peach",label:"蜜桃酱"},{key:"text",label:"经典文字"}]},
    {label:"原有动物",items:[
        {key:"cat",label:"小橘猫"},{key:"bunny",label:"桃桃兔"},
        {key:"panda",label:"团团熊"},{key:"frog",label:"青豆蛙"},{key:"penguin",label:"冰冰鹅"}]},
    {label:"立体动物",items:[
        {key:"jelly-cat",label:"小橘猫"},{key:"jelly-shiba",label:"柴犬"},
        {key:"jelly-rabbit",label:"垂耳兔"},{key:"jelly-panda",label:"大熊猫"},
        {key:"jelly-fox",label:"小狐狸"},{key:"jelly-penguin",label:"企鹅宝宝"},
        {key:"jelly-bear",label:"小熊"},{key:"jelly-seal",label:"海豹"}]}
]
function groupOf(key){
    for(let i=0;i<groups.length;i++)
        if(groups[i].items.some(item=>item.key===key))return i
    return 0
}
function labelOf(key){
    let found=groups[groupOf(key)].items.find(item=>item.key===key)
    return found?found.label:groups[0].items[0].label
}
function total(){return groups.reduce((n,g)=>n+g.items.length,0)}
function isAnimal(key){return groups[2].items.some(item=>item.key===key)}

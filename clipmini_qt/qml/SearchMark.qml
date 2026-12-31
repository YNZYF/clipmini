import QtQuick
import QtQuick.Controls

// Plain text from local records; only our own bounded markup is rendered.
Label {
    id:mark
    property string plain:""
    property string needle:""
    property color matchInk:Theme.accent
    function htmlSafe(value){return value.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;")}
    function marked(value,q){
        if(!q.trim())return htmlSafe(value)
        const terms=q.trim().split(/\s+/).filter(t=>!!t).slice(0,12)
        const folded=value.toLowerCase(), spans=[]
        for(let term of terms){
            const n=term.toLowerCase()
            if(!n.length)continue
            let i=folded.indexOf(n)
            while(i>=0&&spans.length<96){spans.push([i,Math.min(value.length,i+n.length)]);i=folded.indexOf(n,i+n.length)}
        }
        spans.sort((a,b)=>a[0]-b[0]||b[1]-a[1])
        let last=0,out=""
        while(spans.length){
            let s=spans.shift(),start=Math.max(last,s[0]),end=s[1]
            while(spans.length&&spans[0][0]<=end)end=Math.max(end,spans.shift()[1])
            if(end<=start)continue
            out+=htmlSafe(value.slice(last,start))+"<font color='"+String(matchInk)+"'><b>"+htmlSafe(value.slice(start,end))+"</b></font>"
            last=end
        }
        return out+htmlSafe(value.slice(last))
    }
    text:marked(plain,needle)
    textFormat:Text.StyledText
    elide:Text.ElideRight
    maximumLineCount:1
    color:Theme.ink
}

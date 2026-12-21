    function expand(field,event,multiline){
        if(event.key!==Qt.Key_Space || field.inputMethodComposing || field.selectedText || event.modifiers!==Qt.NoModifier)return
        let pos=field.cursorPosition
        let match=field.text.slice(0,pos).match(/(?:^|\s)\/([a-zA-Z][\w-]{0,23})$/)
        if(!match)return
        let value=backend.tools.expansion(match[1])
        if(!value)return
        event.accepted=true
        if(!multiline)value=value.replace(/[\r\n]+/g," ")
        let begin=pos-match[1].length-1
        field.remove(begin,pos);field.insert(begin,value);field.cursorPosition=begin+value.length
    }

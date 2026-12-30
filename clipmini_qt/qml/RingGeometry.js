.pragma library

// All logical coordinates are in the rendered ring itself. Never mix physical
// monitor pixels, window top-left offsets, or layout editor slot capacity.
var tau = Math.PI * 2
function signed(a) { return ((a+Math.PI)%tau+tau)%tau-Math.PI }
function angle(index,count) { return -Math.PI/2+index*tau/Math.max(1,count) }
function span(count) { return tau/Math.max(1,count) }
function measure(w,h,outer,inner) {
    return {cx:w/2,cy:h/2,outer:outer,inner:inner,mid:(outer+inner)/2}
}
function polar(g,x,y) {
    var dx=x-g.cx,dy=y-g.cy
    return {r:Math.hypot(dx,dy),a:Math.atan2(dy,dx)}
}
function at(g,r,a) { return {x:g.cx+Math.cos(a)*r,y:g.cy+Math.sin(a)*r} }
// A hairline visual separator is also a non-actionable separator.
function gap(angularSpan) { return Math.min(.018,angularSpan*.035) }
function indexAt(p,band,count,mid,step) {
    if(!count||p.r<band.inner||p.r>band.outer)return -1
    var rel=signed(p.a-mid),i
    if(count*step>=tau-1e-8) {
        var u=((p.a-mid+step/2)%tau+tau)%tau
        i=Math.floor(u/step)%count
        return Math.abs(signed(p.a-(mid+i*step)))<=step/2-gap(step)?i:-1
    }
    i=Math.floor(rel/step+count/2)
    if(i<0||i>=count)return -1
    var a=mid+(i-(count-1)/2)*step
    return Math.abs(signed(p.a-a))<=step/2-gap(step)?i:-1
}
function primaryIndex(p,band,count) {return indexAt(p,band,count,angle(0,count),span(count))}
function fanStep(count,parentCount,midRadius) {
    // A fan with more entries spreads farther instead of squeezing labels.
    return Math.min(tau/Math.max(1,count),Math.max(span(parentCount)*.46,64/Math.max(1,midRadius)))
}
function fanAngle(group,i,count,parentCount,midRadius) {
    return angle(group,parentCount)+(i-(count-1)/2)*fanStep(count,parentCount,midRadius)
}
function fanIndex(p,band,group,count,parentCount) {
    if(group<0||!count)return -1
    var step=fanStep(count,parentCount,band.mid)
    // Use the exact start angle for a full-circle fan as well as partial fans.
    var first=fanAngle(group,0,count,parentCount,band.mid)
    return indexAt(p,band,count,count*step>=tau-1e-8?first:angle(group,parentCount),step)
}
function towardFan(p,group,count,parentCount,midRadius) {
    return group>=0&&count>0&&Math.abs(signed(p.a-angle(group,parentCount)))<=Math.min(Math.PI,fanStep(count,parentCount,midRadius)*count/2+.035)
}
function textWidth(r,step,limit) {
    return Math.max(23,Math.min(limit,2*r*Math.sin(Math.min(Math.PI,step)*.5)-10))
}

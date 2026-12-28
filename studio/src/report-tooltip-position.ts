export function tooltipPosition(point:{x:number;y:number},size:{width:number;height:number},viewport:{width:number;height:number}){
 const gap=14,margin=12;
 let left=point.x+gap,top=point.y+gap;
 if(left+size.width>viewport.width-margin)left=point.x-size.width-gap;
 if(top+size.height>viewport.height-margin)top=point.y-size.height-gap;
 return {left:Math.max(margin,Math.min(viewport.width-size.width-margin,left)),top:Math.max(margin,Math.min(viewport.height-size.height-margin,top))};
}

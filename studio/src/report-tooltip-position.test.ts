import {describe,it,expect} from 'vitest';
import {tooltipPosition} from './report-tooltip-position';
describe('report tooltip cursor positioning',()=>{
 it('follows the cursor near the bottom of a bar instead of the chart top',()=>{
  expect(tooltipPosition({x:300,y:500},{width:240,height:100},{width:1100,height:800})).toEqual({left:314,top:514});
 });
 it('flips beside viewport edges without cutting the tooltip',()=>{
  expect(tooltipPosition({x:900,y:630},{width:240,height:100},{width:920,height:650})).toEqual({left:646,top:516});
 });
 it('clamps long tooltips within the available viewport',()=>{
  const result=tooltipPosition({x:5,y:5},{width:240,height:300},{width:320,height:500});
  expect(result.left).toBeGreaterThanOrEqual(12);expect(result.top).toBeGreaterThanOrEqual(12);
  expect(result.left+240).toBeLessThanOrEqual(308);expect(result.top+300).toBeLessThanOrEqual(488);
 });
});

import type {Part} from './domain';

/** Replace the payer's counterpart without touching individual debit allocations. */
export function replacePaymentCredit(rows:Part[],code:string,previousCode=''):Part[]{
 const credits=rows.filter(row=>row.side==='credit');
 const distinct=new Set(credits.map(row=>row.code.trim()).filter(Boolean));
 return rows.map(row=>{
  if(row.side!=='credit')return row;
  const replace=credits.length===1||!row.code.trim()||distinct.size<=1||!!previousCode&&row.code===previousCode;
  return replace&&row.code!==code?{...row,code}:row;
 });
}

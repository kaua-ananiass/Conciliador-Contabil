/** Small, readable synthetic PDF used only by integration checks. */
export function receiptPdf(){
 const lines=['COMPROVANTE FICTICIO PARA TESTE','Fornecedor: FORNECEDOR TESTE','Documento: 123','Data de pagamento: 01/12/2026','Conta pagadora: BANCO TESTE','Valor principal: R$ 1.000,00','Juros: R$ 12,46','Total efetivamente pago: R$ 1.012,46'];
 const stream=`BT /F1 17 Tf 50 770 Td ${lines.map((line,i)=>`${i?'0 -34 Td ':''}(${line}) Tj`).join('\n')} ET`;
 const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',`<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`];
 let data='%PDF-1.4\n';const offsets=[0];for(let i=0;i<objects.length;i++){offsets.push(Buffer.byteLength(data));data+=`${i+1} 0 obj\n${objects[i]}\nendobj\n`;}
 const xref=Buffer.byteLength(data);data+=`xref\n0 6\n0000000000 65535 f \n${offsets.slice(1).map(offset=>`${String(offset).padStart(10,'0')} 00000 n \n`).join('')}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;return Buffer.from(data);
}

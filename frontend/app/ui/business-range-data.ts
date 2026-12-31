// Mirror the server's worksheet and request bounds, using the selected sheet inventory.
export type SheetDimensions={rows:number;columns:number};
export const ROW_LIMIT=4000,COLUMN_LIMIT=150,CELL_LIMIT=500,APPROVAL_LIMIT=100;
export function checkTableRange(range:readonly number[],sheet:SheetDimensions|undefined){
 const invalid=(message:string,cells=0)=>({message,cells,requiresApproval:false});
 if(!sheet||!Number.isSafeInteger(sheet.rows)||!Number.isSafeInteger(sheet.columns)||sheet.rows<2||sheet.columns<1)return invalid("Select a sheet with a header and at least one data row.");
 if(sheet.rows>ROW_LIMIT||sheet.columns>COLUMN_LIMIT)return invalid("Sheet exceeds the supported 4,000-row or 150-column limit.");
 if(range.length!==4||range.some(n=>!Number.isSafeInteger(n)||n<1))return invalid("Enter positive whole numbers for all four bounds.");
 const [firstRow,lastRow,firstColumn,lastColumn]=range;
 if(firstRow>lastRow||firstColumn>lastColumn)return invalid("Last row and column must not precede their first bounds.");
 if(lastRow>sheet.rows||lastColumn>sheet.columns)return invalid("Range exceeds this sheet's "+sheet.rows+" rows × "+sheet.columns+" columns.");
 if(lastRow===firstRow)return invalid("Select a header row and at least one data row.");
 const cells=(lastRow-firstRow+1)*(lastColumn-firstColumn+1);
 if(cells>CELL_LIMIT)return invalid("Select at most 500 cells.",cells);
 return {message:"",cells,requiresApproval:cells>APPROVAL_LIMIT};
}

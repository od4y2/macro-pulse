// For plain labels and values that have already been computed. Keep conditional
// data access and expensive formatting inside the branch that uses them.
export const bilingual=(zh:boolean)=>(chinese:string,english:string)=>zh?chinese:english

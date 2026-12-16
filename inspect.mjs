import { FileBlob, SpreadsheetFile } from 'file:///C:/Program%20Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1215-218-0_26.1215.218.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
const path='D:/Projects/School Managment System/Job_Search_Pakistan_Dec_2026.xlsx'; const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(path));
for(const n of ['Cover Letters']){const s=wb.worksheets.getItem(n); console.log(JSON.stringify(s.getRange('B7:K17').values));}

import type {ReactNode} from "react";

const MODEL_LABELS:Record<string,string>={
 tfidf_logistic:"TF-IDF Logistic Regression",
 tfidf_linear_svm:"TF-IDF Linear SVM",
 robust_statistics:"Robust Statistics",
 isolation_forest:"Isolation Forest",
};

export function modelLabel(id:string){
 return Object.prototype.hasOwnProperty.call(MODEL_LABELS,id)?MODEL_LABELS[id]:id.replaceAll("_"," ");
}

type Field=readonly [label:string,value:ReactNode];
export function Metadata({fields}:{fields:readonly Field[]}){
 return <dl className="technical-fields">{fields.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value??"Not reported"}</dd></div>)}</dl>
}

export function TechnicalDetails({title="Technical details",fields,children}:{title?:string;fields?:readonly Field[];children?:ReactNode}){
 return <details className="technical-details"><summary>{title}</summary><div className="technical-body">{fields&&<Metadata fields={fields}/>} {children}</div></details>
}

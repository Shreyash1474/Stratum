export type Doc={id:string;filename:string;department:string;format:string;status:string;error?:string;version:number;visibility:string;can_manage:boolean;chunk_status:string;chunk_count:number;chunk_strategy:string;chunk_error?:string;index_status:string;index_count:number;index_model?:string;index_revision?:string;index_error?:string};
export type User={user_id:string;organization_id:string;email:string;organization:string;role:string};
export type Section={position:number;locator:string;content:string};
export type Chunk={id:string;position:number;kind:string;parent_id:string|null;content:string;token_count:number;token_count_method:string;model_token_count:number|null;embedding_model:string|null;provenance:{sources:{locator:string;section_position:number}[];heading_path:string[]}};

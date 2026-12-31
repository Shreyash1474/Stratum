export type Doc={effective_category?:string|null;classification_status?:string;classification_reviewed?:boolean;id:string;filename:string;size_bytes?:number;created_at?:string;family_id?:string;department:string;format:string;status:string;error?:string;version:number;visibility:string;can_manage:boolean;chunk_status:string;chunk_count:number;chunk_strategy:string;chunk_error?:string;index_status:string;index_count:number;index_model?:string;index_revision?:string;index_error?:string};
export type User={user_id:string;organization_id:string;email:string;organization:string;role:string};
export type Section={position:number;locator:string;content:string};
export type Chunk={id:string;position:number;kind:string;parent_id:string|null;content:string;token_count:number;token_count_method:string;model_token_count:number|null;embedding_model:string|null;provenance:{sources:{locator:string;section_position:number}[];heading_path:string[]}};

export type LibrarySummary={total:number;ready:number;failed:number;ingestion:number;chunking:number;indexing:number;chunk_count:number;index_count:number;department:Record<string,number>;format:Record<string,number>};
export type LibraryResponse={items:Doc[];total:number;summary:LibrarySummary};

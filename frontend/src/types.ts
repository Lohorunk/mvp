export type Criterion={id:string;external:string;name:string;full_name?:string;weight:string;rule:string;kind:string;source_system:string;category?:string;subcategory?:string;max_points?:string;rules?:{points:string;condition:string}[];source_cell?:string};
export type Row=Criterion&{value:string|null;status:string;points:string|null;contribution:string|null;source:string;loaded_at:string|null};
export type Category={id:string;name:string;total:string|null;max_total:string;achievement:string|null;present:number;count:number};
export type Result={station:string;station_name:string;group_id:string;station_class:number;period:string;method:string;rank:number|null;status:string;reasons:string[];total:string|null;max_total:string;achievement:string|null;categories:Category[];point_sum:string;max_points:string;rows:Row[];fresh:boolean;calculated_at:string|null;saved_result_id:number|null};
export type Ranking=Pick<Result,'station'|'station_name'|'station_class'|'group_id'|'period'|'method'|'status'|'reasons'|'total'|'max_total'|'achievement'|'categories'|'rank'>;
export type Trend={period:string;total:string|null;max_total:string;achievement:string|null;status:string;categories:Category[]};
export type Analytics={trend:Trend[];matrix:Ranking[];traffic_light:{green_min:number;yellow_min:number;description:string}};

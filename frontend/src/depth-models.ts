const pose=['Relative depth','Pose estimation','Pose conditioning'];
export const depthVariants=[
 {id:'da3-small',name:'DA3-SMALL',parameters:'0.08B',series:'Any-view',license:'Apache 2.0',capabilities:[...pose],candidate:true},
 {id:'da3-base',name:'DA3-BASE',parameters:'0.12B',series:'Any-view',license:'Apache 2.0',capabilities:[...pose],candidate:true},
 {id:'da3-large-11',name:'DA3-LARGE-1.1',parameters:'0.35B',series:'Any-view',license:'CC BY-NC 4.0',capabilities:[...pose]},
 {id:'da3-large',name:'DA3-LARGE',parameters:'0.35B',series:'Any-view',license:'CC BY-NC 4.0',capabilities:[...pose]},
 {id:'da3-giant-11',name:'DA3-GIANT-1.1',parameters:'1.15B',series:'Any-view',license:'CC BY-NC 4.0',capabilities:[...pose,'Gaussian splatting']},
 {id:'da3-giant',name:'DA3-GIANT',parameters:'1.15B',series:'Any-view',license:'CC BY-NC 4.0',capabilities:[...pose,'Gaussian splatting']},
 {id:'da3-nested-11',name:'DA3NESTED-GIANT-LARGE-1.1',parameters:'1.40B',series:'Nested',license:'CC BY-NC 4.0',capabilities:[...pose,'Gaussian splatting','Metric depth','Sky segmentation']},
 {id:'da3-nested',name:'DA3NESTED-GIANT-LARGE',parameters:'1.40B',series:'Nested',license:'CC BY-NC 4.0',capabilities:[...pose,'Gaussian splatting','Metric depth','Sky segmentation']},
 {id:'da3-metric',name:'DA3METRIC-LARGE',parameters:'0.35B',series:'Monocular metric depth',license:'Apache 2.0',capabilities:['Relative depth','Metric depth','Sky segmentation']},
 {id:'da3-mono',name:'DA3MONO-LARGE',parameters:'0.35B',series:'Monocular depth',license:'Apache 2.0',capabilities:['Relative depth','Sky segmentation']},
];

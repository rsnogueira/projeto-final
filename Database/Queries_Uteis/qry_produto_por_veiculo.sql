Select
	ap.CodigoAplicacao,
	ap.DescricaoAplicacao ,
	ap.Combustivel, 
	ap.FaixaAno,
 	p.*
from APLICACAO ap 
INNER JOIN PRODUTO_APLICACAO pa ON pa.CodigoAplicacao = ap.CodigoAplicacao 
inner join PRODUTO p on p.CodigoProduto = pa.CodigoProduto
where ap.CodigoAplicacao in (15365,
15367,
15368,
15369,
15370,
15371,
15372,
15373,
15374,
15375,
31383,
31483,
32111,
34585,
34586,
34588,
34589,
34590)
and upper(p.DescricaoProduto) like '%BRONZINA%' 
Order by ap.DescricaoAplicacao 
;
/**
 * Query: Produtos de veículos da Nissan.
 */ 
Select -- count(distinct (p.CodigoProduto)) as qt 
	p.CodigoProduto,
	p.QtdProduto
from PRODUTO p
inner join PRODUTO_APLICACAO pa on pa.CodigoProduto = p.CodigoProduto 
inner join APLICACAO ap on ap.CodigoAplicacao = pa.CodigoAplicacao 
WHERE ap.CodigoFabricante = 73	-- NISSAN
and p.PrecoProduto is not null ;
-- 51 produtos tem preço
-- 131 produtos não tem preço

-- Verificação (1): Carros + produtos que tem quant em estoque.
Select 
	ap.DescricaoAplicacao , ap.Motorizacao , ap.Combustivel , ap.FaixaAno ,    
	p.CodigoProduto, p.DescricaoProduto, p.PrecoProduto,  
	p.QtdProduto
from PRODUTO p
inner join PRODUTO_APLICACAO pa on pa.CodigoProduto = p.CodigoProduto 
inner join APLICACAO ap on ap.CodigoAplicacao = pa.CodigoAplicacao 
WHERE ap.CodigoFabricante = 73	-- NISSAN
and p.PrecoProduto is not null 
AND QtdProduto > 0;

-- Verificação (2): Carros + produtos que NÃO tem quant em estoque.
Select 
	ap.DescricaoAplicacao , ap.Motorizacao , ap.Combustivel , ap.FaixaAno ,    
	p.CodigoProduto, p.DescricaoProduto, p.PrecoProduto,  
	p.QtdProduto
from PRODUTO p
inner join PRODUTO_APLICACAO pa on pa.CodigoProduto = p.CodigoProduto 
inner join APLICACAO ap on ap.CodigoAplicacao = pa.CodigoAplicacao 
WHERE ap.CodigoFabricante = 73	-- NISSAN
and p.PrecoProduto is not null 
AND QtdProduto = 0;
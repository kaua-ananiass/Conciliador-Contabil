use serde_json::{json,Value};

pub fn definitions()->Vec<Value>{
    let text=||json!({"type":["string","null"]});
    let page=||json!({"type":["integer","null"],"minimum":0,"maximum":1000});
    let fields=vec![
        ("consultar_configuracoes","Lista configurações locais completas da empresa/plano, incluindo regras pausadas e contas pagadoras inativas. tipo regras, contas_pagadoras ou planilhas. Pesquisa opcional por ID, nome ou código; paginação de 100. Use IDs reais para propor rule_update, rule_delete, bank_update ou workbook_update. Editar regras é diferente de escolher uma regra para um novo pagamento.",json!({"tipo":{"type":"string","enum":["regras","contas_pagadoras","planilhas"]},"pesquisa":text(),"pagina":page()})),
        ("consultar_pagamentos","Localiza pagamentos locais existentes e todas as suas partidas, inclusive múltiplos e grupos antigos. Conta pagadora e planilha são filtros exatos; competência AAAA-MM. Use conta e lado para localizar divergências sem incluir pagamentos já corretos. Retorna IDs para propostas payment_update. Apenas leitura; paginação de 100.",json!({"id":{"type":["integer","null"],"minimum":1},"competencia":text(),"planilha":text(),"conta_pagadora":text(),"fornecedor":text(),"documento":text(),"conta":text(),"lado":{"type":["string","null"],"enum":["debit","credit",null]},"pagina":page()})),
        ("consultar_notas","Pesquisa notas reais no Fiscal da empresa atual por número exato, fornecedor semelhante ou período. Valores em centavos. Paginação de 100; tipo incoming (entrada), outgoing (saída) ou all. Nunca use linha digitável como número da nota.",json!({"numero":text(),"fornecedor":text(),"inicio":text(),"fim":text(),"tipo":{"type":["string","null"],"enum":["incoming","outgoing","all",null]},"pagina":page()})),
        ("consultar_fornecedores","Identifica fornecedores com notas de entrada da empresa atual, aceitando nomes parciais ou semelhantes. Semelhança é sugestão, não comprovação de identidade.",json!({"nome":text()})),
        ("consultar_regras","Localiza regras ativas da empresa/plano por nome cadastrado do fornecedor e conta pagadora. Apresente as regras e PERGUNTE se o usuário quer usar antes de gerar o pagamento.",json!({"fornecedor":text(),"conta_pagadora":text()})),
        ("consultar_contas","Pesquisa códigos e descrições no plano completo de contas analíticas confirmadas da empresa/plano atuais.",json!({"pesquisa":text()})),
        ("consultar_historico","Consulta documento ou fornecedor em TODOS os lançamentos locais (origem local) ou no banco Contábil ao vivo (origem contabil). Datas ISO inclusivas, até um ano por chamada; sem datas usa últimos 365 dias. Retorna débitos/créditos efetivos; uso anterior não garante classificação atual. Paginação de 100.",json!({"fornecedor":text(),"documento":text(),"inicio":text(),"fim":text(),"origem":{"type":["string","null"],"enum":["local","contabil",null]},"pagina":page()})),
    ];
    fields.into_iter().map(|(name,description,properties)|{
        let required:Vec<_>=properties.as_object().unwrap().keys().cloned().collect();
        json!({"type":"function","name":name,"description":description,"strict":true,"parameters":{"type":"object","properties":properties,"required":required,"additionalProperties":false}})
    }).collect()
}

pub fn calls(output:&[Value])->Result<Vec<(String,String,Value)>,String>{
    let mut result=Vec::new();
    for item in output.iter().filter(|item|item["type"]=="function_call"){
        let name=item["name"].as_str().ok_or("Consulta sem nome.")?;
        if !definitions().iter().any(|tool|tool["name"]==name){return Err("Consulta do assistente não permitida.".into());}
        let id=item["call_id"].as_str().filter(|id|!id.is_empty()&&id.len()<200).ok_or("Identificador da consulta inválido.")?;
        if result.iter().any(|(other,_,_)|other==id){return Err("Consulta duplicada na resposta.".into());}
        let raw=item["arguments"].as_str().filter(|raw|raw.len()<=4000).ok_or("Filtros da consulta inválidos.")?;
        let args:Value=serde_json::from_str(raw).map_err(|_|"Filtros da consulta incompletos.")?;
        let definition=definitions().into_iter().find(|tool|tool["name"]==name).unwrap();
        let props=definition["parameters"]["properties"].as_object().unwrap();
        let obj=args.as_object().ok_or("Filtros da consulta inválidos.")?;
        if obj.keys().any(|key|!props.contains_key(key)){return Err("Campo da consulta não permitido.".into());}
        result.push((id.to_string(),name.to_string(),args));
    }
    if result.len()>5{return Err("Consultas demais na mesma etapa.".into());}
    Ok(result)
}

#[cfg(test)]mod tests{
    use super::*;
    #[test]fn schemas_are_strict_and_cannot_set_scope_or_credentials(){for tool in definitions(){let p=&tool["parameters"];assert_eq!(p["additionalProperties"],false);assert_eq!(p["required"].as_array().unwrap().len(),p["properties"].as_object().unwrap().len());for key in ["company","sql","password","settings","plan"]{assert!(p["properties"][key].is_null());}}}
    #[test]fn reject_arbitrary_operations_and_filters(){for (name,args) in [("delete","{}"),("consultar_notas","{\"company\":99}"),("consultar_notas","{")]{assert!(calls(&[json!({"type":"function_call","name":name,"call_id":"c1","arguments":args})]).is_err());}}
}

## Contar sem listar
A análise combinatória ensina a descobrir **quantas possibilidades** existem sem precisar escrever todas. É a base da probabilidade e aparece em senhas, placas, comissões, filas, anagramas e cardápios.

## Princípio fundamental da contagem
Se uma decisão pode ser tomada de m maneiras e, para cada uma delas, outra pode ser tomada de n maneiras, o total é **m × n**. Com 3 camisas e 4 bermudas, são 12 combinações de roupa. Para etapas independentes, multiplique; para escolhas alternativas ("ou"), some.

> Um truque que organiza tudo: desenhe um traço para cada posição ("casa") e escreva quantas opções existem em cada uma. Comece sempre pela casa que tem **restrição**.

## Fatorial
n! é o produto dos números de n até 1. 5! = 5 · 4 · 3 · 2 · 1 = 120. Por convenção, 0! = 1.

## Permutações
Permutação é a troca de ordem de elementos em fila.

- **Simples:** n elementos distintos podem ser ordenados de **n!** maneiras. 4 pessoas em fila: 4! = 24.
- **Com repetição:** se há elementos repetidos, divide-se pelo fatorial de cada repetição. Os anagramas da palavra ARARA são 5! ÷ (3! · 2!) = 10.
- **Circular:** n elementos em uma mesa redonda formam (n − 1)! arranjos.

## Arranjos e combinações
Aqui se escolhe p elementos entre n. A pergunta decisiva é: **trocar a ordem muda o resultado?**

- **Arranjo (a ordem importa):** A(n, p) = n! ÷ (n − p)!. Escolher presidente e vice entre 8 pessoas: 8 · 7 = 56.
- **Combinação (a ordem não importa):** C(n, p) = n! ÷ [p! · (n − p)!]. Escolher uma comissão de 3 pessoas entre 8: C(8, 3) = 56.

Exemplos de senha: com 4 dígitos de 0 a 9 podendo repetir, são 10⁴ = 10.000 senhas; com dígitos todos diferentes, 10 · 9 · 8 · 7 = 5.040.

## Estratégias que ajudam
- Quando a restrição é "pelo menos um", calcule o total e **subtraia** os casos que não servem.
- Para "grupos que ficam juntos", trate o grupo como um único elemento e depois permute dentro dele.
- Em problemas com muitas condições, divida em casos separados e some.

## Pontos de atenção
- Não decore fórmulas sem entender: monte as casas e raciocine, as fórmulas saem naturalmente.
- Releia o enunciado para descobrir se há repetição permitida, se a ordem importa e se há elementos iguais.
- Verifique se o resultado faz sentido: uma contagem com restrições nunca é maior que a contagem sem restrições.

## Como estudar
Resolva muitos problemas pequenos desenhando as casas, e só depois associe cada um a arranjo, combinação ou permutação. Em seguida use a contagem como base para os problemas de probabilidade.

namespace SmartStock.Cadastros.Dominio;

/// <summary>Regra de negócio violada. Vira {"erro": "..."} com o status HTTP informado.</summary>
public class ErroDeNegocio : Exception
{
    public int Status { get; }

    public ErroDeNegocio(string mensagem, int status = StatusCodes.Status400BadRequest) : base(mensagem)
    {
        Status = status;
    }
}

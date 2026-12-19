using System.IO.Pipes;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace PaperKavi.Agent;

public sealed record Manifest(string Key, string[] Hashes, int Copies, string Duplex, bool Colour)
{
    public static bool Hex(string? value, int length) =>
        value?.Length == length && value.All(c => char.IsAsciiHexDigitLower(c));

    public void Validate()
    {
        if (!Hex(Key, 32) || Hashes is not { Length: >= 1 and <= 200 }
            || Hashes.Any(h => !Hex(h, 64)) || Copies is < 1 or > 100
            || Duplex is not ("single" or "long" or "short"))
            throw new InvalidDataException();
    }

    public IEnumerable<int> Sequence()
    {
        Validate();
        for (int copy = 0; copy < Copies; copy++)
        {
            for (int side = 0; side < Hashes.Length; side++)
                yield return side;
            if (Duplex != "single" && Hashes.Length % 2 != 0)
                yield return -1;
        }
    }

    public byte[] ReadSide(string root, int side)
    {
        Validate();
        if (side < 0 || side >= Hashes.Length || !Path.IsPathFullyQualified(root))
            throw new InvalidDataException();
        string path = root;
        foreach (var part in new[] { "print", Key, $"{side}.png" })
        {
            path = Path.Combine(path, part);
            if (File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint))
                throw new InvalidDataException();
        }

        using var stream = File.OpenRead(path);
        if (stream.Length is < 1 or > 7_000_000) throw new InvalidDataException();
        var bytes = new byte[stream.Length];
        stream.ReadExactly(bytes);
        if (!CryptographicOperations.FixedTimeEquals(SHA256.HashData(bytes), Convert.FromHexString(Hashes[side])))
            throw new InvalidDataException();
        return bytes;
    }
}

internal sealed record Launch(string Pipe, string Secret, string Root);
internal sealed record Request(string Secret, string Action, string? Printer, Manifest? Manifest);

internal static class Program
{
    static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        MaxDepth = 6
    };

    static async Task<int> Main(string[] args)
    {
        try
        {
            var launch = JsonSerializer.Deserialize<Launch>(Console.ReadLine() ?? "", Options)!;
            if (!Manifest.Hex(launch.Secret, 64) || !Manifest.Hex(launch.Pipe, 32))
                return 1;
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(15));
            using var pipe = new NamedPipeServerStream("paperkavi-" + launch.Pipe,
                PipeDirection.InOut, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly);
            Console.WriteLine("ready");
            await pipe.WaitForConnectionAsync(timeout.Token);
            var size = new byte[4];
            await pipe.ReadExactlyAsync(size, timeout.Token);
            int count = BitConverter.ToInt32(size);
            if (count is < 1 or > 32768) return 1;
            var buffer = new byte[count];
            await pipe.ReadExactlyAsync(buffer, timeout.Token);
            var request = JsonSerializer.Deserialize<Request>(buffer, Options)!;
            if (!Manifest.Hex(request.Secret, 64) || !CryptographicOperations.FixedTimeEquals(
                Encoding.ASCII.GetBytes(launch.Secret), Encoding.ASCII.GetBytes(request.Secret)))
                return 1;

            object result = request.Action switch
            {
                "ping" => new { ok = true },
                "list" => new { printers = WindowsPrinter.List() },
                "submit" when args is ["--dispatch"] && request.Printer is not null && request.Manifest is not null
                    => new { job = WindowsPrinter.Print(launch.Root, request.Printer, request.Manifest) },
                _ => throw new InvalidDataException()
            };
            var response = JsonSerializer.SerializeToUtf8Bytes(result, Options);
            if (response.Length > 1_048_576) return 1;
            await pipe.WriteAsync(BitConverter.GetBytes(response.Length));
            await pipe.WriteAsync(response);
            await pipe.FlushAsync();
            pipe.WaitForPipeDrain();
            return 0;
        }
        catch (Exception)
        {
            Console.Error.WriteLine("Agent request failed. Check local device and job state.");
            return 1;
        }
    }
}

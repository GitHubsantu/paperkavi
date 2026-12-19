using PaperKavi.Agent;

string hash = new('a', 64);
Manifest valid = new(new string('b', 32), [hash, hash, hash], 2, "long", true);
if (!valid.Sequence().SequenceEqual([0, 1, 2, -1, 0, 1, 2, -1]))
    throw new Exception("Duplex copy boundary");
if (!(valid with { Duplex = "single" }).Sequence().SequenceEqual([0, 1, 2, 0, 1, 2]))
    throw new Exception("Simplex copies");

foreach (var invalid in new[] {
    valid with { Key = "../unsafe" },
    valid with { Copies = 0 },
    valid with { Copies = 101 },
    valid with { Hashes = [] },
    valid with { Hashes = ["invalid"] },
    valid with { Duplex = "auto" }
})
{
    try
    {
        invalid.Validate();
        throw new Exception("Unsafe manifest accepted");
    }
    catch (InvalidDataException) { }
}
Console.WriteLine("8 agent checks passed. No device accessed.");

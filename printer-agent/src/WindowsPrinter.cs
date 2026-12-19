using System.Drawing.Printing;
using System.Runtime.InteropServices;

namespace PaperKavi.Agent;

internal static class WindowsPrinter
{
    static readonly string[] VirtualDevices = ["Microsoft Print to PDF", "Microsoft XPS Document Writer", "Fax"];

    internal static List<object> List()
    {
        var result = new List<object>();
        foreach (string name in PrinterSettings.InstalledPrinters)
        {
            var printer = new PrinterSettings { PrinterName = name };
            if (!printer.IsValid || VirtualDevices.Contains(name)) continue;
            var page = printer.DefaultPageSettings;
            var sizes = printer.PaperSizes.Cast<PaperSize>().ToArray();
            var a4 = sizes.FirstOrDefault(s => s.Kind == PaperKind.A4);
            if (a4 != null) page.PaperSize = a4;
            var bounds = page.PrintableArea;
            result.Add(new
            {
                name,
                colour = printer.SupportsColor,
                duplex = printer.CanDuplex,
                a4 = a4 != null,
                paper = sizes.Select(s => s.PaperName).ToArray(),
                trays = printer.PaperSources.Cast<PaperSource>().Select(t => t.SourceName).ToArray(),
                dpi = printer.PrinterResolutions.Cast<PrinterResolution>().Select(d => new[] { d.X, d.Y }).ToArray(),
                printableHundredthsInch = new[] { bounds.X, bounds.Y, bounds.Width, bounds.Height }
            });
        }
        return result;
    }

    internal static int Print(string root, string name, Manifest manifest)
    {
        manifest.Validate();
        if (!PrinterSettings.InstalledPrinters.Cast<string>().Contains(name) || VirtualDevices.Contains(name))
            throw new InvalidDataException();
        var printer = new PrinterSettings { PrinterName = name, Copies = 1, PrintToFile = false };
        if (!printer.IsValid || (manifest.Colour && !printer.SupportsColor)
            || (manifest.Duplex != "single" && !printer.CanDuplex))
            throw new InvalidDataException();

        var page = printer.DefaultPageSettings;
        page.PaperSize = printer.PaperSizes.Cast<PaperSize>().First(s => s.Kind == PaperKind.A4);
        page.Landscape = false;
        page.Color = manifest.Colour;
        if (printer.CanDuplex)
            printer.Duplex = manifest.Duplex switch
            {
                "long" => Duplex.Vertical,
                "short" => Duplex.Horizontal,
                _ => Duplex.Simplex
            };
        for (int i = 0; i < manifest.Hashes.Length; i++)
            manifest.ReadSide(root, i);

        IntPtr mode = printer.GetHdevmode(page);
        IntPtr dc = IntPtr.Zero;
        try
        {
            IntPtr pointer = GlobalLock(mode);
            if (pointer == IntPtr.Zero) throw new InvalidOperationException();
            try { dc = CreateDC("WINSPOOL", name, null, pointer); }
            finally { GlobalUnlock(mode); }
            if (dc == IntPtr.Zero) throw new InvalidOperationException();
            return Submit(root, manifest, dc);
        }
        finally
        {
            if (dc != IntPtr.Zero) DeleteDC(dc);
            GlobalFree(mode);
        }
    }

    static int Submit(string root, Manifest manifest, IntPtr dc)
    {
        var info = new DocInfo { Size = Marshal.SizeOf<DocInfo>(), Name = "PaperKavi" };
        int id = StartDoc(dc, ref info);
        if (id <= 0) throw new InvalidOperationException();
        try
        {
            int width = GetDeviceCaps(dc, 8);
            int height = GetDeviceCaps(dc, 10);
            int dpiX = GetDeviceCaps(dc, 88);
            int dpiY = GetDeviceCaps(dc, 90);
            if (width <= 0 || height <= 0 || dpiX <= 0 || dpiY <= 0)
                throw new InvalidOperationException();

            foreach (int side in manifest.Sequence())
            {
                if (StartPage(dc) <= 0) throw new InvalidOperationException();
                if (side >= 0)
                {
                    using var data = new MemoryStream(manifest.ReadSide(root, side));
                    using var image = Image.FromStream(data, false, true);
                    if (image.Size != new Size(1240, 1754)) throw new InvalidDataException();
                    using var graphics = Graphics.FromHdc(dc);
                    graphics.PageUnit = GraphicsUnit.Pixel;
                    float scale = Math.Min((float)width / dpiX / image.Width, (float)height / dpiY / image.Height);
                    float w = scale * image.Width * dpiX;
                    float h = scale * image.Height * dpiY;
                    graphics.DrawImage(image, (width - w) / 2, (height - h) / 2, w, h);
                }
                if (EndPage(dc) <= 0) throw new InvalidOperationException();
            }
            if (EndDoc(dc) <= 0) throw new InvalidOperationException();
            return id;
        }
        catch
        {
            AbortDoc(dc);
            throw;
        }
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct DocInfo
    {
        public int Size;
        public string Name;
        public IntPtr Output;
        public IntPtr DataType;
        public int Flags;
    }

    [DllImport("kernel32")] static extern IntPtr GlobalLock(IntPtr handle);
    [DllImport("kernel32")] static extern bool GlobalUnlock(IntPtr handle);
    [DllImport("kernel32")] static extern IntPtr GlobalFree(IntPtr handle);
    [DllImport("gdi32", CharSet = CharSet.Unicode)] static extern IntPtr CreateDC(string driver, string device, string? output, IntPtr mode);
    [DllImport("gdi32", CharSet = CharSet.Unicode)] static extern int StartDoc(IntPtr dc, ref DocInfo info);
    [DllImport("gdi32")] static extern int GetDeviceCaps(IntPtr dc, int index);
    [DllImport("gdi32")] static extern int StartPage(IntPtr dc);
    [DllImport("gdi32")] static extern int EndPage(IntPtr dc);
    [DllImport("gdi32")] static extern int EndDoc(IntPtr dc);
    [DllImport("gdi32")] static extern int AbortDoc(IntPtr dc);
    [DllImport("gdi32")] static extern bool DeleteDC(IntPtr dc);
}

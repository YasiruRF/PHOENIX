# Generated from grammar/CVML.g4 by ANTLR 4.13.2
from antlr4 import *
if "." in __name__:
    from .CVMLParser import CVMLParser
else:
    from CVMLParser import CVMLParser

# This class defines a complete generic visitor for a parse tree produced by CVMLParser.

class CVMLVisitor(ParseTreeVisitor):

    # Visit a parse tree produced by CVMLParser#document.
    def visitDocument(self, ctx:CVMLParser.DocumentContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#header.
    def visitHeader(self, ctx:CVMLParser.HeaderContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#block.
    def visitBlock(self, ctx:CVMLParser.BlockContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#member.
    def visitMember(self, ctx:CVMLParser.MemberContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#field.
    def visitField(self, ctx:CVMLParser.FieldContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#claim.
    def visitClaim(self, ctx:CVMLParser.ClaimContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#composed.
    def visitComposed(self, ctx:CVMLParser.ComposedContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#slot.
    def visitSlot(self, ctx:CVMLParser.SlotContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#SlotString.
    def visitSlotString(self, ctx:CVMLParser.SlotStringContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#SlotList.
    def visitSlotList(self, ctx:CVMLParser.SlotListContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#attr.
    def visitAttr(self, ctx:CVMLParser.AttrContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#StringValue.
    def visitStringValue(self, ctx:CVMLParser.StringValueContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#DateValue.
    def visitDateValue(self, ctx:CVMLParser.DateValueContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#PresentValue.
    def visitPresentValue(self, ctx:CVMLParser.PresentValueContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by CVMLParser#ListValue.
    def visitListValue(self, ctx:CVMLParser.ListValueContext):
        return self.visitChildren(ctx)



del CVMLParser